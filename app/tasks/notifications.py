from celery import shared_task
from celery.utils.log import get_task_logger

from app.core.db import get_session_ctx
from app.models.notification import NotificationType
from app.tasks.async_utils import run_async

logger = get_task_logger(__name__)


@shared_task(name="app.tasks.notifications.task_send_message")
def task_send_message(telegram_id: int, notification_type: str, context: dict) -> None:
    run_async(_send_message, telegram_id, NotificationType(notification_type), context)


async def _send_message(telegram_id: int, notification_type: NotificationType, context: dict) -> None:
    from app.services.notification_service import NotificationService

    async with get_session_ctx() as session:
        service = NotificationService(session)
        await service.notify_user(telegram_id, notification_type, context)


@shared_task(name="app.tasks.notifications.task_admin_alert")
def task_admin_alert(message: str) -> None:
    """
    Отправляет уведомление всем администраторам с ролью superadmin/finance
    (например, о подозрительной активности или сбое интеграции).
    """
    run_async(_admin_alert, message)


async def _admin_alert(message: str) -> None:
    from sqlalchemy import select

    from app.integrations.telegram import get_telegram_client
    from app.models.admin import Admin, AdminRole

    async with get_session_ctx() as session:
        result = await session.execute(
            select(Admin).where(Admin.role.in_([AdminRole.SUPERADMIN, AdminRole.FINANCE]))
        )
        admins = result.scalars().all()

    client = get_telegram_client()
    for admin in admins:
        try:
            await client.send_message(admin.telegram_id, f"⚠️ <b>Внимание</b>\n{message}")
        except Exception as exc:  # noqa: BLE001
            logger.warning("admin_alert_failed", admin_id=admin.id, error=str(exc))


@shared_task(name="app.tasks.notifications.task_send_email")
def task_send_email(to_address: str, subject: str, body: str) -> None:
    """Заглушка для email-уведомлений (например, чеков для бухгалтерии)."""
    logger.info("email_task_called", to=to_address, subject=subject)
