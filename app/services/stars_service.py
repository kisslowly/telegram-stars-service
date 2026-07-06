from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import get_logger
from app.core.redis import distributed_lock
from app.integrations.telegram import StarsDeliveryNotConfigured, TelegramAPIError, get_telegram_client
from app.models.order import OrderStatus
from app.models.stars_transaction import StarsTransaction, StarsTransactionStatus
from app.repositories.order_repository import OrderRepository
from app.repositories.payment_repository import StarsTransactionRepository

logger = get_logger(__name__)


class StarsDeliveryError(Exception):
    pass


class StarsService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.orders = OrderRepository(session)
        self.transactions = StarsTransactionRepository(session)

    async def send_stars(self, order_id: int) -> None:
        """
        Начисляет Stars по оплаченному заказу. Идемпотентно: при повторном
        вызове (например, ретрай Celery) уже завершённая транзакция не
        обрабатывается повторно.
        """
        lock_key = f"stars:send:{order_id}"
        async with distributed_lock(lock_key):
            order = await self.orders.get_by_id(order_id)
            if not order:
                raise ValueError(f"Заказ {order_id} не найден")

            if order.status == OrderStatus.COMPLETED:
                logger.info("stars_already_sent", order_id=order_id)
                return

            if order.status != OrderStatus.PAID and order.status != OrderStatus.STARS_PENDING:
                raise ValueError(
                    f"Заказ {order_id} должен быть в статусе PAID для начисления Stars, "
                    f"текущий статус: {order.status}"
                )

            tx = await self.transactions.get_by_order_id(order.id)
            if tx is None:
                tx = StarsTransaction(order_id=order.id, stars=order.stars_amount)
                await self.transactions.create(tx)

            await self.orders.update_status(order, OrderStatus.STARS_PENDING)
            await self.session.commit()

            client = get_telegram_client()
            try:
                telegram_tx_id = await client.deliver_stars(
                    telegram_id=order.user.telegram_id,
                    stars_amount=order.stars_amount,
                    reference=str(order.uuid),
                )
            except StarsDeliveryNotConfigured:
                # Точка интеграции не настроена — фиксируем как ошибку конфигурации,
                # заказ уходит в FAILED и требует ручного вмешательства/донастройки.
                await self.transactions.update_status(tx, StarsTransactionStatus.FAILED)
                await self.orders.update_status(order, OrderStatus.FAILED)
                await self.orders.add_event(order.id, "stars_delivery_not_configured")
                await self.session.commit()
                logger.error("stars_delivery_not_configured", order_id=order_id)
                raise
            except TelegramAPIError as exc:
                await self.transactions.update_status(tx, StarsTransactionStatus.RETRYING)
                await self.orders.add_event(order.id, "stars_send_failed", {"error": str(exc)})
                await self.session.commit()
                logger.warning("stars_send_failed_will_retry", order_id=order_id, error=str(exc))
                raise StarsDeliveryError(str(exc)) from exc

            await self.transactions.update_status(
                tx, StarsTransactionStatus.SENT, telegram_transaction_id=telegram_tx_id
            )
            await self.orders.update_status(order, OrderStatus.COMPLETED)
            await self.orders.add_event(order.id, "stars_sent", {"telegram_tx_id": telegram_tx_id})
            await self.session.commit()

            logger.info("stars_sent", order_id=order_id, stars=order.stars_amount)
