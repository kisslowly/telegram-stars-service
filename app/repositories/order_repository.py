import uuid

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from datetime import datetime

from app.models.order import Order, OrderStatus
from app.models.order_event import OrderEvent


class OrderRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def create(self, order: Order) -> Order:
        self.session.add(order)
        await self.session.flush()
        return order

    async def get_by_id(self, order_id: int) -> Order | None:
        result = await self.session.execute(select(Order).where(Order.id == order_id))
        return result.scalar_one_or_none()

    async def get_by_id_for_update(self, order_id: int) -> Order | None:
        """
        SELECT FOR UPDATE — блокирует строку заказа на время транзакции.
        Защищает от race condition (два параллельных webhook'а,
        которые пытаются изменить один заказ).
        """
        result = await self.session.execute(
            select(Order).where(Order.id == order_id).with_for_update()
        )
        return result.scalar_one_or_none()

    async def get_by_uuid(self, order_uuid: uuid.UUID | str) -> Order | None:
        result = await self.session.execute(select(Order).where(Order.uuid == order_uuid))
        return result.scalar_one_or_none()

    async def get_by_invoice_payload(self, invoice_payload: str) -> Order | None:
        result = await self.session.execute(
            select(Order).where(Order.invoice_payload == invoice_payload)
        )
        return result.scalar_one_or_none()

    async def get_by_invoice_payload_for_update(self, invoice_payload: str) -> Order | None:
        """
        SELECT FOR UPDATE по invoice_payload — для идемпотентной
        обработки платежа внутри транзакции.
        """
        result = await self.session.execute(
            select(Order)
            .where(Order.invoice_payload == invoice_payload)
            .with_for_update()
        )
        return result.scalar_one_or_none()

    async def get_by_telegram_charge_id(self, charge_id: str) -> Order | None:
        result = await self.session.execute(
            select(Order).where(Order.telegram_payment_charge_id == charge_id)
        )
        return result.scalar_one_or_none()

    async def list_for_user(self, user_id: int, page: int = 1, page_size: int = 20) -> tuple[list[Order], int]:
        base_query = select(Order).where(Order.user_id == user_id).order_by(Order.created_at.desc())
        total = await self.session.scalar(
            select(func.count()).select_from(base_query.subquery())
        )
        result = await self.session.execute(
            base_query.offset((page - 1) * page_size).limit(page_size)
        )
        return list(result.scalars().all()), total or 0

    async def list_admin(
        self,
        status_filter: OrderStatus | None = None,
        page: int = 1,
        page_size: int = 50,
    ) -> tuple[list[Order], int]:
        query = select(Order).options(selectinload(Order.user)).order_by(Order.created_at.desc())
        if status_filter:
            query = query.where(Order.status == status_filter)

        # count-запрос использует отдельный query без selectinload,
        # чтобы не загружать связанные данные лишний раз
        count_query = select(func.count()).select_from(
            select(Order).where(Order.status == status_filter).subquery()
            if status_filter
            else select(Order).subquery()
        )
        total = await self.session.scalar(count_query)
        result = await self.session.execute(query.offset((page - 1) * page_size).limit(page_size))
        return list(result.scalars().all()), total or 0

    async def update_status(self, order: Order, status: OrderStatus) -> Order:
        order.status = status
        await self.session.flush()
        return order

    async def add_event(self, order_id: int, event: str, payload: dict | None = None) -> None:
        self.session.add(OrderEvent(order_id=order_id, event=event, payload=payload))
        await self.session.flush()

    async def get_expired_orders(self, cutoff: datetime) -> list[Order]:
        result = await self.session.execute(
            select(Order).where(
                Order.status.in_([OrderStatus.CREATED, OrderStatus.INVOICE_SENT]),
                Order.created_at < cutoff,
            )
        )
        return list(result.scalars().all())

    async def get_statistics(self) -> dict:
        total_orders = await self.session.scalar(select(func.count()).select_from(Order)) or 0
        completed_orders = await self.session.scalar(
            select(func.count()).select_from(Order).where(Order.status == OrderStatus.COMPLETED)
        ) or 0
        failed_orders = await self.session.scalar(
            select(func.count()).select_from(Order).where(
                Order.status.in_([OrderStatus.FAILED, OrderStatus.EXPIRED])
            )
        ) or 0
        total_stars = await self.session.scalar(
            select(func.coalesce(func.sum(Order.stars_amount), 0)).where(
                Order.status == OrderStatus.COMPLETED
            )
        ) or 0
        total_revenue = await self.session.scalar(
            select(func.coalesce(func.sum(Order.price), 0)).where(Order.status == OrderStatus.COMPLETED)
        ) or 0
        return {
            "total_orders": total_orders,
            "completed_orders": completed_orders,
            "failed_orders": failed_orders,
            "total_stars_sold": int(total_stars),
            "total_revenue": float(total_revenue),
        }
