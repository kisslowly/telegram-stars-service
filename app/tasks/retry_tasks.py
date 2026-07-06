from celery import shared_task
from celery.utils.log import get_task_logger

from app.core.db import get_session_ctx
from app.models.order import OrderStatus
from app.tasks.async_utils import run_async

logger = get_task_logger(__name__)


@shared_task(name="app.tasks.retry_tasks.task_retry_order", bind=True, max_retries=3)
def task_retry_order(self, order_id: int) -> None:
    """
    Повторно проводит заказ через нужный этап в зависимости от текущего
    статуса: PAID/STARS_PENDING -> повторная отправка Stars.
    Используется админ-панелью (`POST /admin/retry`).
    """
    try:
        run_async(_retry_order, order_id)
    except Exception as exc:  # noqa: BLE001
        logger.error("retry_order_failed", order_id=order_id, error=str(exc))
        raise self.retry(exc=exc, countdown=60)


async def _retry_order(order_id: int) -> None:
    from app.repositories.order_repository import OrderRepository
    from app.services.stars_service import StarsService

    async with get_session_ctx() as session:
        repo = OrderRepository(session)
        order = await repo.get_by_id(order_id)
        if not order:
            logger.warning("retry_order_not_found", order_id=order_id)
            return

        if order.status in (OrderStatus.PAID, OrderStatus.STARS_PENDING, OrderStatus.FAILED):
            if order.status == OrderStatus.FAILED:
                await repo.update_status(order, OrderStatus.PAID)
                await session.commit()
            service = StarsService(session)
            await service.send_stars(order.id)
        else:
            logger.info("retry_order_no_action", order_id=order_id, status=order.status.value)
