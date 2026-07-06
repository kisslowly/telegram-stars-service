"""initial schema

Revision ID: 0001_initial
Revises:
Create Date: 2026-07-06 00:00:00

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None

order_status_enum = postgresql.ENUM(
    "created", "invoice_sent", "paid", "stars_pending", "completed",
    "failed", "expired", "refunded", "cancelled",
    name="order_status",
)
payment_status_enum = postgresql.ENUM("pending", "confirmed", "failed", "refunded", name="payment_status")
stars_tx_status_enum = postgresql.ENUM("pending", "sent", "failed", "retrying", name="stars_transaction_status")
notification_type_enum = postgresql.ENUM(
    "order_created", "payment_confirmed", "stars_sent", "order_failed", "admin_alert",
    name="notification_type",
)
notification_status_enum = postgresql.ENUM("pending", "sent", "failed", name="notification_status")
admin_role_enum = postgresql.ENUM("superadmin", "finance", "support", "viewer", name="admin_role")


def upgrade() -> None:
    bind = op.get_bind()
    order_status_enum.create(bind, checkfirst=True)
    payment_status_enum.create(bind, checkfirst=True)
    stars_tx_status_enum.create(bind, checkfirst=True)
    notification_type_enum.create(bind, checkfirst=True)
    notification_status_enum.create(bind, checkfirst=True)
    admin_role_enum.create(bind, checkfirst=True)

    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("telegram_id", sa.BigInteger(), nullable=False),
        sa.Column("username", sa.String(64), nullable=True),
        sa.Column("language", sa.String(8), server_default="ru", nullable=False),
        sa.Column("is_blocked", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.UniqueConstraint("telegram_id", name="uq_users_telegram_id"),
    )
    op.create_index("ix_users_telegram_id", "users", ["telegram_id"])

    op.create_table(
        "admins",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("telegram_id", sa.BigInteger(), nullable=False),
        sa.Column("role", admin_role_enum, server_default="viewer", nullable=False),
        sa.Column("permissions", postgresql.ARRAY(sa.String()), server_default="{}", nullable=False),
        sa.Column("password_hash", sa.String(256), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.UniqueConstraint("telegram_id", name="uq_admins_telegram_id"),
    )
    op.create_index("ix_admins_telegram_id", "admins", ["telegram_id"])

    op.create_table(
        "orders",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("uuid", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("stars_amount", sa.Integer(), nullable=False),
        sa.Column("price", sa.Numeric(12, 2), nullable=False),
        sa.Column("currency", sa.String(8), server_default="XTR", nullable=False),
        sa.Column("status", order_status_enum, server_default="created", nullable=False),
        sa.Column("invoice_payload", sa.String(128), nullable=False),
        sa.Column("telegram_payment_charge_id", sa.String(128), nullable=True),
        sa.Column("provider_payment_charge_id", sa.String(128), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.UniqueConstraint("uuid", name="uq_orders_uuid"),
        sa.UniqueConstraint("invoice_payload", name="uq_orders_invoice_payload"),
    )
    op.create_index("ix_orders_uuid", "orders", ["uuid"])
    op.create_index("ix_orders_user_id", "orders", ["user_id"])
    op.create_index("ix_orders_status", "orders", ["status"])
    op.create_index("ix_orders_invoice_payload", "orders", ["invoice_payload"])
    op.create_index("ix_orders_telegram_payment_charge_id", "orders", ["telegram_payment_charge_id"])

    op.create_table(
        "payments",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("order_id", sa.Integer(), sa.ForeignKey("orders.id", ondelete="CASCADE"), nullable=False),
        sa.Column("telegram_charge_id", sa.String(128), nullable=True),
        sa.Column("provider_charge_id", sa.String(128), nullable=True),
        sa.Column("status", payment_status_enum, server_default="pending", nullable=False),
        sa.Column("paid_amount", sa.Numeric(12, 2), nullable=True),
        sa.Column("currency", sa.String(8), server_default="XTR", nullable=False),
        sa.Column("paid_at", sa.String(64), nullable=True),
        sa.Column("raw_update", postgresql.JSONB(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.UniqueConstraint("order_id", name="uq_payments_order_id"),
    )
    op.create_index("ix_payments_order_id", "payments", ["order_id"])
    op.create_index("ix_payments_telegram_charge_id", "payments", ["telegram_charge_id"])

    op.create_table(
        "stars_transactions",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("order_id", sa.Integer(), sa.ForeignKey("orders.id", ondelete="CASCADE"), nullable=False),
        sa.Column("telegram_transaction_id", sa.String(128), nullable=True),
        sa.Column("stars", sa.Integer(), nullable=False),
        sa.Column("status", stars_tx_status_enum, server_default="pending", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.UniqueConstraint("order_id", name="uq_stars_transactions_order_id"),
    )
    op.create_index("ix_stars_transactions_order_id", "stars_transactions", ["order_id"])
    op.create_index(
        "ix_stars_transactions_telegram_transaction_id", "stars_transactions", ["telegram_transaction_id"]
    )

    op.create_table(
        "order_events",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("order_id", sa.Integer(), sa.ForeignKey("orders.id", ondelete="CASCADE"), nullable=False),
        sa.Column("event", sa.String(64), nullable=False),
        sa.Column("payload", postgresql.JSONB(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_order_events_order_id", "order_events", ["order_id"])

    op.create_table(
        "notifications",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("type", notification_type_enum, nullable=False),
        sa.Column("status", notification_status_enum, server_default="pending", nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_notifications_user_id", "notifications", ["user_id"])

    op.create_table(
        "audit_logs",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("admin_id", sa.Integer(), sa.ForeignKey("admins.id", ondelete="SET NULL"), nullable=True),
        sa.Column("action", sa.String(64), nullable=False),
        sa.Column("entity", sa.String(64), nullable=False),
        sa.Column("old_data", postgresql.JSONB(), nullable=True),
        sa.Column("new_data", postgresql.JSONB(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )


def downgrade() -> None:
    op.drop_table("audit_logs")
    op.drop_table("notifications")
    op.drop_table("order_events")
    op.drop_table("stars_transactions")
    op.drop_table("payments")
    op.drop_table("orders")
    op.drop_table("admins")
    op.drop_table("users")

    bind = op.get_bind()
    admin_role_enum.drop(bind, checkfirst=True)
    notification_status_enum.drop(bind, checkfirst=True)
    notification_type_enum.drop(bind, checkfirst=True)
    stars_tx_status_enum.drop(bind, checkfirst=True)
    payment_status_enum.drop(bind, checkfirst=True)
    order_status_enum.drop(bind, checkfirst=True)
