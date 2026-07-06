from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.payment import Payment, PaymentStatus
from app.models.stars_transaction import StarsTransaction, StarsTransactionStatus


class PaymentRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def create(self, payment: Payment) -> Payment:
        self.session.add(payment)
        await self.session.flush()
        return payment

    async def get_by_order_id(self, order_id: int) -> Payment | None:
        result = await self.session.execute(select(Payment).where(Payment.order_id == order_id))
        return result.scalar_one_or_none()

    async def get_by_telegram_charge_id(self, charge_id: str) -> Payment | None:
        result = await self.session.execute(
            select(Payment).where(Payment.telegram_charge_id == charge_id)
        )
        return result.scalar_one_or_none()

    async def get_by_telegram_charge_id_for_update(self, charge_id: str) -> Payment | None:
        """
        SELECT FOR UPDATE — блокирует строку payment на время транзакции.
        Защищает от race condition при одновременных webhook'ах.
        """
        result = await self.session.execute(
            select(Payment)
            .where(Payment.telegram_charge_id == charge_id)
            .with_for_update()
        )
        return result.scalar_one_or_none()

    async def get_by_order_id_for_update(self, order_id: int) -> Payment | None:
        """
        SELECT FOR UPDATE по order_id — блокирует строку payment.
        """
        result = await self.session.execute(
            select(Payment)
            .where(Payment.order_id == order_id)
            .with_for_update()
        )
        return result.scalar_one_or_none()

    async def update_status(self, payment: Payment, status: PaymentStatus) -> Payment:
        payment.status = status
        await self.session.flush()
        return payment


class StarsTransactionRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def create(self, tx: StarsTransaction) -> StarsTransaction:
        self.session.add(tx)
        await self.session.flush()
        return tx

    async def get_by_order_id(self, order_id: int) -> StarsTransaction | None:
        result = await self.session.execute(
            select(StarsTransaction).where(StarsTransaction.order_id == order_id)
        )
        return result.scalar_one_or_none()

    async def update_status(
        self,
        tx: StarsTransaction,
        status: StarsTransactionStatus,
        telegram_transaction_id: str | None = None,
    ) -> StarsTransaction:
        tx.status = status
        if telegram_transaction_id:
            tx.telegram_transaction_id = telegram_transaction_id
        await self.session.flush()
        return tx
