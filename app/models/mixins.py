from datetime import datetime

from sqlalchemy import DateTime, Integer, func
from sqlalchemy.orm import Mapped, mapped_column


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class VersionMixin:
    """
    Optimistic Lock: каждая запись имеет версию, которая инкрементируется
    при каждом обновлении. При попытке обновить устаревшую версию
    SQLAlchemy сгенерирует StaleDataError — защита от race condition.
    """
    version: Mapped[int] = mapped_column(Integer, default=1, server_default="1", nullable=False)
