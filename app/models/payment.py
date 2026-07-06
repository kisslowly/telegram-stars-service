import decimal
import enum
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Integer, Numeric, String
from sqlalchemy import Enum as SAEnum
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base
from app.models.mixins import TimestampMixin, VersionMixin


class PaymentStatus(str, enum.Enum):
    PENDING = "pending"
    CONFIRMED = "confirmed"
    FAILED = "failed"
    REFUNDED = "refunded"


class Payment(Base, TimestampMixin, VersionMixin):
    __tablename__ = "payments"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    order_id: Mapped[int] = mapped_column(
        ForeignKey("orders.id", ondelete="CASCADE"), unique=True, index=True
    )

    # UNIQUE на telegram_charge_id — идемпотентность на уровне БД:
    # повторный webhook с тем же charge_id не может создать дубль
    telegram_charge_id: Mapped[str | None] = mapped_column(String(128), unique=True, index=True, nullable=True)
    provider_charge_id: Mapped[str | None] = mapped_column(String(128), nullable=True)

    status: Mapped[PaymentStatus] = mapped_column(
        SAEnum(PaymentStatus, name="payment_status"), default=PaymentStatus.PENDING
    )
    # Decimal, а не float — для финансовых сумм
    paid_amount: Mapped[decimal.Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
    currency: Mapped[str] = mapped_column(String(8), default="XTR")
    paid_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    raw_update: Mapped[dict] = mapped_column(JSONB, nullable=True)

    order: Mapped["Order"] = relationship(back_populates="payment", lazy="joined")  # noqa: F821

    __table_args__ = (
        CheckConstraint("paid_amount IS NULL OR paid_amount > 0", name="ck_payments_amount_positive"),
    )

    def __repr__(self) -> str:
        return f"<Payment id={self.id} order_id={self.order_id} status={self.status}>"
