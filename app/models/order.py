import decimal
import enum
import uuid as uuid_lib

from sqlalchemy import CheckConstraint, ForeignKey, Integer, Numeric, String
from sqlalchemy import Enum as SAEnum
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base
from app.models.mixins import TimestampMixin, VersionMixin


class OrderStatus(str, enum.Enum):
    CREATED = "created"          # заказ создан, ожидает оплаты
    INVOICE_SENT = "invoice_sent"  # инвойс отправлен пользователю
    PAID = "paid"                # оплата подтверждена Telegram
    STARS_PENDING = "stars_pending"  # начисление Stars в процессе
    COMPLETED = "completed"      # Stars успешно начислены
    FAILED = "failed"            # ошибка на любом из этапов
    EXPIRED = "expired"          # истёк срок ожидания оплаты
    REFUNDED = "refunded"        # выполнен возврат средств
    CANCELLED = "cancelled"      # отменён пользователем/админом


class Order(Base, TimestampMixin, VersionMixin):
    __tablename__ = "orders"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    uuid: Mapped[uuid_lib.UUID] = mapped_column(
        UUID(as_uuid=True), unique=True, index=True, default=uuid_lib.uuid4
    )
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), index=True)

    stars_amount: Mapped[int] = mapped_column(Integer, nullable=False)
    # Цена в Decimal, а не float — финансовая точность критична
    price: Mapped[decimal.Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    currency: Mapped[str] = mapped_column(String(8), default="XTR", server_default="XTR")

    status: Mapped[OrderStatus] = mapped_column(
        SAEnum(OrderStatus, name="order_status"), default=OrderStatus.CREATED, index=True
    )

    invoice_payload: Mapped[str] = mapped_column(String(128), unique=True, index=True)
    telegram_payment_charge_id: Mapped[str | None] = mapped_column(String(128), nullable=True, index=True)
    provider_payment_charge_id: Mapped[str | None] = mapped_column(String(128), nullable=True)

    user: Mapped["User"] = relationship(back_populates="orders", lazy="joined")  # noqa: F821
    payment: Mapped["Payment"] = relationship(  # noqa: F821
        back_populates="order", uselist=False, lazy="noload", cascade="all, delete-orphan"
    )
    stars_transaction: Mapped["StarsTransaction"] = relationship(  # noqa: F821
        back_populates="order", uselist=False, lazy="noload", cascade="all, delete-orphan"
    )
    events: Mapped[list["OrderEvent"]] = relationship(  # noqa: F821
        back_populates="order", lazy="noload", cascade="all, delete-orphan"
    )

    __table_args__ = (
        CheckConstraint("stars_amount > 0", name="ck_orders_stars_amount_positive"),
        CheckConstraint("price > 0", name="ck_orders_price_positive"),
    )

    def __repr__(self) -> str:
        return f"<Order id={self.id} uuid={self.uuid} status={self.status}>"
