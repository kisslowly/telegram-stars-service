"""fix payment.paid_at type: str -> DateTime(timezone=True)

Revision ID: 0002_fix_payment_paid_at_type
Revises: 0001_initial
Create Date: 2026-07-06 00:00:00

"""
from alembic import op
import sqlalchemy as sa

revision = "0002_fix_payment_paid_at_type"
down_revision = "0001_initial"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Создаём временную колонку с правильным типом, переносим данные,
    # удаляем старую, переименовываем новую.
    # PostgreSQL не умеет просто ALTER COLUMN TYPE из varchar в timestamp
    # с невалидными данными, поэтому используем USING для конвертации.
    op.execute(
        """
        ALTER TABLE payments
        ALTER COLUMN paid_at TYPE TIMESTAMP WITH TIME ZONE
        USING CASE
            WHEN paid_at IS NULL OR paid_at = '' THEN NULL
            ELSE paid_at::TIMESTAMP WITH TIME ZONE
        END
        """
    )


def downgrade() -> None:
    # Обратная миграция: timestamp -> varchar
    op.execute(
        """
        ALTER TABLE payments
        ALTER COLUMN paid_at TYPE VARCHAR(64)
        USING paid_at::VARCHAR(64)
        """
    )