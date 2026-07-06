"""
Базовый класс Celery-задач с поддержкой Dead Letter Queue (DLQ).

При исчерпании ретраев (on_failure) автоматически сохраняет
полную трассировку стека и контекст в таблицу dead_letter_queue
для последующего анализа и ручного ретрая.
"""
import asyncio
import logging

from celery import Task

logger = logging.getLogger(__name__)


class DLQAwareTask(Task):
    """
    Celery-задача, которая при провале после всех ретраев
    пишет информацию в таблицу dead_letter_queue.
    """

    abstract = True
    max_retries = 5

    def on_failure(self, exc, task_id, args, kwargs, einfo):
        """Вызывается при окончательном провале задачи (после всех ретраев)."""
        corr_id = kwargs.get("correlation_id", "unknown")

        # Сохраняем в DLQ через асинхронную сессию
        try:
            loop = asyncio.get_event_loop()
            if loop.is_running():
                loop.create_task(_save_to_dlq(corr_id, self.name, args, kwargs, exc, einfo))
            else:
                loop.run_until_complete(_save_to_dlq(corr_id, self.name, args, kwargs, exc, einfo))
        except Exception as e:
            logger.error(f"failed to save DLQ entry: {e}")

        super().on_failure(exc, task_id, args, kwargs, einfo)


async def _save_to_dlq(corr_id, task_name, args, kwargs, exc, einfo):
    """Асинхронное сохранение записи в Dead Letter Queue."""
    from app.core.db import AsyncSessionLocal
    from app.models.dlq import DeadLetterQueue

    async with AsyncSessionLocal() as session:
        async with session.begin():
            session.add(DeadLetterQueue(
                correlation_id=corr_id,
                task_name=task_name,
                task_args={"args": list(args) if args else [], "kwargs": kwargs},
                error_message=str(exc),
                traceback=str(einfo) if einfo else "",
            ))