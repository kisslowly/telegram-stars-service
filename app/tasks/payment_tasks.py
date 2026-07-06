from celery import shared_task
from celery.utils.log import get_task_logger

from app.core.db import get_session_ctx
from app.services.notification_service import NotificationService
from app.services.stars_service import StarsDeliveryError, StarsService
from app.tasks.async_utils import run_async
from app.tasks.celery import celery_app  # noqa: F401  (ensures app is configured on import)

logger = get_task_logger(__name__)


@shared_task(
    name="app.tasks.payment_tasks.task_send_stars_for_order",
    bind=True,
    max_retries=5,
    default_retry_delay=30,  # секунд, реальная задержка растёт экспоненциально ниже
)
def task_send_stars_for_order(self, order_id: int) -> None:
    """
    Начисляет Stars по оплаченному заказу. При временной ошибке доставки
    повторяет попытку с экспоненциальной задержкой (acks_late гарантирует,
    что задача не потеряется при падении воркера).
    """
    try:
        run_async(_send_stars, order_id)
    except StarsDeliveryError as exc:
        backoff = 30 * (2**self.request.retries)
        logger.warning("retrying_stars_delivery", order_id=order_id, attempt=self.request.retries, backoff=backoff)
        raise self.retry(exc=exc, countdown=backoff)


async def _send_stars(order_id: int) -> None:
    async with get_session_ctx() as session:
        service = StarsService(session)
        await service.send_stars(order_id)

    async with get_session_ctx() as session:
        from app.repositories.order_repository import OrderRepository
        from app.models.notification import NotificationType

        repo = OrderRepository(session)
        order = await repo.get_by_id(order_id)
        if order:
            notifications = NotificationService(session)
            await notifications.notify_user(
                order.user.telegram_id, NotificationType.STARS_SENT, {"stars": order.stars_amount}
            )


@shared_task(name="app.tasks.payment_tasks.task_verify_payment")
def task_verify_payment(order_id: int) -> None:
    """
    Сверка платежа с провайдером/Telegram (доп. проверка на случай
    рассинхронизации вебхуков). Точка расширения для реальной сверки.
    """
    logger.info("verify_payment_called", order_id=order_id)


@shared_task(name="app.tasks.payment_tasks.task_refund")
def task_refund(order_id: int, telegram_id: int) -> None:
    run_async(_refund, order_id, telegram_id)


async def _refund(order_id: int, telegram_id: int) -> None:
    async with get_session_ctx() as session:
        from app.services.payment_service import PaymentService

        service = PaymentService(session)
        await service.refund(order_id, telegram_id)
