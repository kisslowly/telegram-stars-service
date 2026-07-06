"""
Сервис для работы с Outbox Pattern.

Позволяет сервисам (OrderService, PaymentService) атомарно записывать
события в outbox_events в рамках той же транзакции, что и бизнес-операция.
"""
import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import correlation_id_ctx, get_logger
from app.models.outbox import OutboxEvent

logger = get_logger(__name__)


class OutboxService:
    """
    Регистрирует события для внешних систем.
    Вызов должен происходить внутри открытой транзакции (session.begin()).
    """

    def __init__(self, session: AsyncSession):
        self.session = session

    async def register_event(
        self,
        event_type: str,
        payload: dict,
        correlation_id: str | None = None,
    ) -> OutboxEvent:
        """
        Создаёт запись в outbox_events. Должно вызываться внутри
        async with session.begin() для атомарности.

        Пример:
            async with session.begin():
                order = await orders.create(data)
                await outbox.register_event("order.created", {"order_id": order.id})
        """
        event = OutboxEvent(
            id=uuid.uuid4(),
            correlation_id=correlation_id or correlation_id_ctx.get(),
            event_type=event_type,
            payload=payload,
        )
        self.session.add(event)
        logger.debug("outbox_event_registered", event_type=event_type)
        return event