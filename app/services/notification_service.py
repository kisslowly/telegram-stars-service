from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import get_logger
from app.integrations.telegram import TelegramAPIError, get_telegram_client
from app.models.notification import Notification, NotificationStatus, NotificationType
from app.repositories.user_repository import UserRepository

logger = get_logger(__name__)

_TEMPLATES: dict[NotificationType, str] = {
    NotificationType.ORDER_CREATED: "Ваш заказ на {stars} Stars создан. Ожидаем оплату.",
    NotificationType.PAYMENT_CONFIRMED: "Оплата получена ✅. Начинаем начисление {stars} Stars.",
    NotificationType.STARS_SENT: "Готово! {stars} Stars зачислены на ваш аккаунт 🎉",
    NotificationType.ORDER_FAILED: (
        "К сожалению, при обработке заказа на {stars} Stars произошла ошибка. "
        "Наша команда уже разбирается, средства будут возвращены при необходимости."
    ),
    NotificationType.ADMIN_ALERT: "{message}",
}


class NotificationService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.users = UserRepository(session)

    async def notify_user(
        self,
        telegram_id: int,
        notification_type: NotificationType,
        context: dict | None = None,
    ) -> None:
        context = context or {}
        user = await self.users.get_by_telegram_id(telegram_id)
        if not user:
            logger.warning("notify_user_not_found", telegram_id=telegram_id)
            return

        message_text = _TEMPLATES[notification_type].format(**context)
        notification = Notification(
            user_id=user.id,
            type=notification_type,
            message=message_text,
            status=NotificationStatus.PENDING,
        )
        self.session.add(notification)
        await self.session.flush()

        client = get_telegram_client()
        try:
            await client.send_message(telegram_id, message_text)
            notification.status = NotificationStatus.SENT
        except TelegramAPIError as exc:
            notification.status = NotificationStatus.FAILED
            logger.warning("notification_send_failed", telegram_id=telegram_id, error=str(exc))

        await self.session.commit()
