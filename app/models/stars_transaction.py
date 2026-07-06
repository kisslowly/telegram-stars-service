import enum

from sqlalchemy import ForeignKey, String
from sqlalchemy import Enum as SAEnum
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base
from app.models.mixins import TimestampMixin


class StarsTransactionStatus(str, enum.Enum):
    PENDING = "pending"
    SENT = "sent"
    FAILED = "failed"
    RETRYING = "retrying"


class StarsTransaction(Base, TimestampMixin):
    __tablename__ = "stars_transactions"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    order_id: Mapped[int] = mapped_column(
        ForeignKey("orders.id", ondelete="CASCADE"), unique=True, index=True
    )
    telegram_transaction_id: Mapped[str | None] = mapped_column(String(128), nullable=True, index=True)
    stars: Mapped[int] = mapped_column(nullable=False)
    status: Mapped[StarsTransactionStatus] = mapped_column(
        SAEnum(StarsTransactionStatus, name="stars_transaction_status"),
        default=StarsTransactionStatus.PENDING,
    )

    order: Mapped["Order"] = relationship(back_populates="stars_transaction", lazy="joined")  # noqa: F821

    def __repr__(self) -> str:
        return f"<StarsTransaction id={self.id} order_id={self.order_id} status={self.status}>"
