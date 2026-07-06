from celery import shared_task
from celery.utils.log import get_task_logger

from app.core.db import get_session_ctx
from app.tasks.async_utils import run_async

logger = get_task_logger(__name__)


@shared_task(name="app.tasks.cleanup_tasks.task_expire_stale_orders")
def task_expire_stale_orders() -> None:
    """Периодическая задача (Celery Beat): помечает просроченные заказы EXPIRED."""
    count = run_async(_expire_stale_orders)
    logger.info("orders_expired", count=count)


async def _expire_stale_orders() -> int:
    from app.services.order_service import OrderService

    async with get_session_ctx() as session:
        service = OrderService(session)
        return await service.expire_stale_orders()


@shared_task(name="app.tasks.cleanup_tasks.task_cleanup_expired_cache")
def task_cleanup_expired_cache() -> None:
    """
    Redis сам удаляет ключи по TTL — эта задача нужна для явной очистки
    паттернов, которые не должны использовать TTL (например, устаревшие
    сессии админки старше срока действия refresh-токена).
    """
    logger.info("cleanup_expired_cache_noop")


@shared_task(name="app.tasks.cleanup_tasks.task_cleanup_orders")
def task_cleanup_orders() -> None:
    """Архивация/удаление очень старых завершённых заказов из горячей таблицы (если требуется)."""
    logger.info("cleanup_orders_noop")


@shared_task(name="app.tasks.cleanup_tasks.task_archive_logs")
def task_archive_logs() -> None:
    """Перенос архивных логов в холодное хранилище (S3/MinIO)."""
    logger.info("archive_logs_noop")
