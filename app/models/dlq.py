"""
Dead Letter Queue — хранилище сбойных задач Celery.

Когда задача исчерпала все ретраи (max_retries), DLQAwareTask
автоматически сохраняет полную трассировку стека и контекст в эту таблицу
для последующего ручного или автоматизированного разбора (Retry/Discard).
"""
import datetime
import uuid

from sqlalchemy import JSON, DateTime, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


class DeadLetterQueue(Base):
    __tablename__ = "dead_letter_queue"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    correlation_id: Mapped[str] = mapped_column(String(36), index=True, nullable=False)
    task_name: Mapped[str] = mapped_column(String(255), nullable=False)
    task_args: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    error_message: Mapped[str] = mapped_column(Text, nullable=False)
    traceback: Mapped[str] = mapped_column(Text, nullable=False)
    failed_at: Mapped[datetime.datetime] = mapped_column(
        DateTime(timezone=True), default=datetime.datetime.utcnow, nullable=False
    )