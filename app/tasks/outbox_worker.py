"""
Celery-воркер для Outbox Pattern.

Читает необработанные события из outbox_events и гарантирует
доставку at-least-once.

Архитектурные решения:
1. `asyncio.run()` — гарантирует изолированный event loop на каждый вызов.
2. `send_task()` вызывается ПОСЛЕ COMMIT транзакции чтения — не держим
   блокировки БД на время сетевых вызовов к Redis/Celery.
3. UPDATE processed использует атомарный SQL-запрос с условием
   `processed = False` — защита от race condition между воркерами
   (второй воркер не перезапишет уже обработанное событие).
4. Каждое событие обновляется в своей короткой транзакции —
   падение одного не откатывает остальные.
"""
import asyncio
from datetime import datetime, timezone

from sqlalchemy import select, update

from app.core.db import AsyncSessionLocal
from app.core.logging import get_logger
from app.models.outbox import OutboxEvent
from app.tasks.celery import celery_app

logger = get_logger(__name__)

EVENT_HANDLERS: dict[str, str] = {
    "send_telegram_notification": "app.tasks.notifications.send_notification",
    "order.created": "app.tasks.notifications.order_created",
    "payment.confirmed": "app.tasks.payment_tasks.task_send_stars_for_order",
}


@celery_app.task(name="tasks.process_outbox_events", bind=True, max_retries=3, default_retry_delay=30)
def process_outbox_events(self):
    """Периодическая задача: разгребает outbox (запускать по расписанию)."""
    return asyncio.run(_async_process_outbox(self))


async def _async_process_outbox(self):
    """
    Три изолированных этапа:
      1) Чтение пачки событий -> COMMIT.
      2) Отправка задач в Celery (вне транзакции).
      3) Атомарный UPDATE processed (по одному событию).
    """
    # --- Шаг 1. Короткая транзакция чтения -------------------------------
    async with AsyncSessionLocal() as session:
        async with session.begin():
            stmt = (
                select(OutboxEvent)
                .where(OutboxEvent.processed == False)  # noqa: E712
                .where(OutboxEvent.retry_count < self.max_retries)
                .order_by(OutboxEvent.created_at.asc())
                .limit(100)
            )
            result = await session.execute(stmt)
            events = list(result.scalars().all())
    # COMMIT — транзакция закрыта.

    if not events:
        return "No events to process"

    # --- Шаг 2. Сетевой I/O (Celery send_task) вне транзакции -------------
    task_results = []
    for event in events:
        celery_task_name = EVENT_HANDLERS.get(event.event_type)
        if celery_task_name:
            try:
                celery_app.send_task(
                    celery_task_name,
                    kwargs={
                        "payload": event.payload,
                        "correlation_id": event.correlation_id,
                    },
                )
                task_results.append((event, True, None))
            except Exception as ex:
                logger.error(
                    "outbox_send_task_failed",
                    event_id=str(event.id),
                    event_type=event.event_type,
                    error=str(ex),
                )
                task_results.append((event, False, ex))
        else:
            logger.warning("no_handler_for_outbox_event", event_type=event.event_type)
            task_results.append((event, True, None))

    # --- Шаг 3. Атомарный UPDATE processed для каждого события -----------
    now = datetime.now(timezone.utc)
    for event, success, _ in task_results:
        async with AsyncSessionLocal() as session:
            async with session.begin():
                if success:
                    # Атомарный UPDATE: обрабатываем только если событие
                    # всё ещё не обработано — защита от параллельных воркеров.
                    stmt = (
                        update(OutboxEvent)
                        .where(OutboxEvent.id == event.id)
                        .where(OutboxEvent.processed == False)  # noqa: E712
                        .values(processed=True, processed_at=now)
                    )
                else:
                    # Инкрементируем retry_count только если событие ещё не обработано.
                    stmt = (
                        update(OutboxEvent)
                        .where(OutboxEvent.id == event.id)
                        .where(OutboxEvent.processed == False)  # noqa: E712
                        .values(retry_count=OutboxEvent.retry_count + 1)
                    )
                result = await session.execute(stmt)
                # result.rowcount == 0 — событие уже обработано другим воркером.
                if result.rowcount == 0:
                    logger.debug("outbox_event_skipped", event_id=str(event.id))

    return f"Processed {len(events)} outbox events"
