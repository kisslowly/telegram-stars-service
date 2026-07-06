import secrets
from datetime import datetime, timedelta, timezone
from decimal import Decimal

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.logging import get_logger
from app.core.redis import distributed_lock
from app.integrations.telegram import get_telegram_client
from app.models.order import Order, OrderStatus
from app.models.order_event import OrderEvent
from app.repositories.order_repository import OrderRepository
from app.repositories.user_repository import UserRepository
from app.schemas.order import OrderCreate

logger = get_logger(__name__)

# Курс: сколько (в копейках/центах) стоит 1 Star.
# Decimal для финансовой точности, а не float.
PRICE_PER_STAR = Decimal("1.00")


class OrderNotFoundError(Exception):
    pass


class OrderService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.orders = OrderRepository(session)
        self.users = UserRepository(session)

    @staticmethod
    def _generate_invoice_payload() -> str:
        return f"stars_{secrets.token_urlsafe(16)}"

    @staticmethod
    def calculate_price(stars_amount: int) -> Decimal:
        """
        Вычисляет цену в Decimal, а не float.
        Финансовые операции требуют точного округления,
        float может дать ошибки накопления.
        """
        return (Decimal(str(stars_amount)) * PRICE_PER_STAR).quantize(Decimal("0.01"))

    async def create_order(self, data: OrderCreate) -> Order:
        """
        Создаёт заказ идемпотентно: блокировка на telegram_id гарантирует,
        что параллельные запросы от одного пользователя не создадут дублей
        в течение TTL блокировки.
        """
        lock_key = f"order:create:{data.telegram_id}:{data.stars_amount}"
        async with distributed_lock(lock_key):
            async with self.session.begin():
                user = await self.users.get_or_create(data.telegram_id)
                if user.is_blocked:
                    raise PermissionError("Пользователь заблокирован")

                price = self.calculate_price(data.stars_amount)
                order = Order(
                    user_id=user.id,
                    stars_amount=data.stars_amount,
                    price=price,
                    currency=settings.TELEGRAM_STARS_CURRENCY,
                    status=OrderStatus.CREATED,
                    invoice_payload=self._generate_invoice_payload(),
                )
                order = await self.orders.create(order)

                self.session.add(OrderEvent(
                    order_id=order.id,
                    event="order_created",
                    payload={"stars_amount": data.stars_amount},
                ))

            logger.info("order_created", order_id=order.id, uuid=str(order.uuid), user_id=user.id)
            return order

    async def create_invoice_link(self, order: Order) -> str:
        if order.status not in (OrderStatus.CREATED,):
            raise ValueError(f"Нельзя создать инвойс для заказа в статусе {order.status}")

        client = get_telegram_client()
        link = await client.create_invoice_link(
            title=f"{order.stars_amount} Telegram Stars",
            description=f"Покупка {order.stars_amount} Stars",
            payload=order.invoice_payload,
            stars_amount=order.stars_amount,
        )

        async with self.session.begin():
            # SELECT FOR UPDATE — блокируем строку заказа
            locked_order = await self.orders.get_by_id_for_update(order.id)
            if not locked_order:
                raise OrderNotFoundError(f"Заказ {order.id} не найден")
            if locked_order.status != OrderStatus.CREATED:
                raise ValueError(f"Нельзя создать инвойс для заказа в статусе {locked_order.status}")

            await self.orders.update_status(locked_order, OrderStatus.INVOICE_SENT)
            self.session.add(OrderEvent(
                order_id=locked_order.id,
                event="invoice_created",
            ))

        return link

    async def get_order_or_raise(self, order_id: int) -> Order:
        order = await self.orders.get_by_id(order_id)
        if not order:
            raise OrderNotFoundError(f"Заказ {order_id} не найден")
        return order

    async def get_order_by_uuid_or_raise(self, order_uuid: str) -> Order:
        order = await self.orders.get_by_uuid(order_uuid)
        if not order:
            raise OrderNotFoundError(f"Заказ {order_uuid} не найден")
        return order

    async def list_user_orders(self, telegram_id: int, page: int = 1, page_size: int = 20):
        user = await self.users.get_by_telegram_id(telegram_id)
        if not user:
            return [], 0
        return await self.orders.list_for_user(user.id, page, page_size)

    async def cancel_order(self, order: Order) -> Order:
        async with self.session.begin():
            locked_order = await self.orders.get_by_id_for_update(order.id)
            if not locked_order:
                raise OrderNotFoundError(f"Заказ {order.id} не найден")
            if locked_order.status not in (OrderStatus.CREATED, OrderStatus.INVOICE_SENT):
                raise ValueError(f"Нельзя отменить заказ в статусе {locked_order.status}")

            locked_order.status = OrderStatus.CANCELLED
            self.session.add(OrderEvent(
                order_id=locked_order.id,
                event="order_cancelled",
            ))

        return locked_order

    async def expire_stale_orders(self) -> int:
        """Помечает просроченные неоплаченные заказы как EXPIRED. Используется Celery-задачей."""
        cutoff = datetime.now(timezone.utc) - timedelta(minutes=settings.ORDER_EXPIRATION_MINUTES)
        stale_orders = await self.orders.get_expired_orders(cutoff)

        for order in stale_orders:
            async with self.session.begin():
                locked_order = await self.orders.get_by_id_for_update(order.id)
                if locked_order and locked_order.status in (OrderStatus.CREATED, OrderStatus.INVOICE_SENT):
                    locked_order.status = OrderStatus.EXPIRED
                    self.session.add(OrderEvent(
                        order_id=locked_order.id,
                        event="order_expired",
                    ))

        return len(stale_orders)
