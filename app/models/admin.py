import enum

from sqlalchemy import BigInteger, String
from sqlalchemy import Enum as SAEnum
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base
from app.models.mixins import TimestampMixin


class AdminRole(str, enum.Enum):
    SUPERADMIN = "superadmin"
    FINANCE = "finance"
    SUPPORT = "support"
    VIEWER = "viewer"


class Admin(Base, TimestampMixin):
    __tablename__ = "admins"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    telegram_id: Mapped[int] = mapped_column(BigInteger, unique=True, index=True)
    role: Mapped[AdminRole] = mapped_column(SAEnum(AdminRole, name="admin_role"), default=AdminRole.VIEWER)
    permissions: Mapped[list[str]] = mapped_column(ARRAY(String), default=list, server_default="{}")
    password_hash: Mapped[str | None] = mapped_column(String(256), nullable=True)

    def __repr__(self) -> str:
        return f"<Admin id={self.id} role={self.role}>"
