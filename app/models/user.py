from sqlalchemy import BigInteger, Boolean, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base
from app.models.mixins import TimestampMixin


class User(Base, TimestampMixin):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    telegram_id: Mapped[int] = mapped_column(BigInteger, unique=True, index=True, nullable=False)
    username: Mapped[str | None] = mapped_column(String(64), nullable=True)
    language: Mapped[str] = mapped_column(String(8), default="ru", server_default="ru")
    is_blocked: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")

    orders: Mapped[list["Order"]] = relationship(back_populates="user", lazy="noload")  # noqa: F821
    notifications: Mapped[list["Notification"]] = relationship(back_populates="user", lazy="noload")  # noqa: F821

    def __repr__(self) -> str:
        return f"<User id={self.id} telegram_id={self.telegram_id}>"
