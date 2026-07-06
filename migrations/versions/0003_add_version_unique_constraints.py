"""add version, unique constraint on payments, check constraints

Revision ID: 0003_add_version_unique_constraints
Revises: 0002_fix_payment_paid_at_type
Create Date: 2026-07-06 00:00:00

"""
from alembic import op
import sqlalchemy as sa

revision = "0003_add_version_unique_constraints"
down_revision = "0002_fix_payment_paid_at_type"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # --- VersionMixin: add version column to orders ---
    op.add_column(
        "orders",
        sa.Column("version", sa.Integer(), server_default="1", nullable=False),
    )

    # --- VersionMixin: add version column to payments ---
    op.add_column(
        "payments",
        sa.Column("version", sa.Integer(), server_default="1", nullable=False),
    )

    # --- Payments: make telegram_charge_id UNIQUE for idempotency at DB level ---
    # First drop the existing non-unique index, then create unique
    op.execute("DROP INDEX IF EXISTS ix_payments_telegram_charge_id")
    op.create_index(
        "uq_payments_telegram_charge_id",
        "payments",
        ["telegram_charge_id"],
        unique=True,
        postgresql_where=sa.text("telegram_charge_id IS NOT NULL"),
    )

    # --- Orders: add CHECK constraints ---
    op.execute(
        "ALTER TABLE orders ADD CONSTRAINT ck_orders_stars_amount_positive "
        "CHECK (stars_amount > 0)"
    )
    op.execute(
        "ALTER TABLE orders ADD CONSTRAINT ck_orders_price_positive "
        "CHECK (price > 0)"
    )

    # --- Payments: add CHECK constraint ---
    op.execute(
        "ALTER TABLE payments ADD CONSTRAINT ck_payments_amount_positive "
        "CHECK (paid_amount IS NULL OR paid_amount > 0)"
    )


def downgrade() -> None:
    # Drop CHECK constraints
    op.execute("ALTER TABLE orders DROP CONSTRAINT IF EXISTS ck_orders_stars_amount_positive")
    op.execute("ALTER TABLE orders DROP CONSTRAINT IF EXISTS ck_orders_price_positive")
    op.execute("ALTER TABLE payments DROP CONSTRAINT IF EXISTS ck_payments_amount_positive")

    # Restore old non-unique index, drop unique
    op.execute("DROP INDEX IF EXISTS uq_payments_telegram_charge_id")
    op.create_index(
        "ix_payments_telegram_charge_id",
        "payments",
        ["telegram_charge_id"],
        unique=False,
    )

    # Drop version columns
    op.drop_column("payments", "version")
    op.drop_column("orders", "version")