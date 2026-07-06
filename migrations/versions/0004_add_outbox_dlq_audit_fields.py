"""add outbox, dlq tables and extend audit_logs

Revision ID: 0004_add_outbox_dlq_audit_fields
Revises: 0003_add_version_unique_constraints
Create Date: 2026-07-06 00:00:00

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0004_add_outbox_dlq_audit_fields"
down_revision = "0003_add_version_unique_constraints"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # --- Outbox events ---
    op.create_table(
        "outbox_events",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, default=sa.text("gen_random_uuid()")),
        sa.Column("correlation_id", sa.String(36), nullable=False, index=True),
        sa.Column("event_type", sa.String(100), nullable=False, index=True),
        sa.Column("payload", postgresql.JSONB(), nullable=False),
        sa.Column("processed", sa.Boolean(), nullable=False, server_default=sa.text("false"), index=True),
        sa.Column("retry_count", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("processed_at", sa.DateTime(timezone=True), nullable=True),
    )

    # --- Dead Letter Queue ---
    op.create_table(
        "dead_letter_queue",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, default=sa.text("gen_random_uuid()")),
        sa.Column("correlation_id", sa.String(36), nullable=False, index=True),
        sa.Column("task_name", sa.String(255), nullable=False),
        sa.Column("task_args", postgresql.JSONB(), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=False),
        sa.Column("traceback", sa.Text(), nullable=False),
        sa.Column("failed_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )

    # --- Extend audit_logs with new fields ---
    op.add_column("audit_logs", sa.Column("correlation_id", sa.String(36), nullable=True, index=True))
    op.add_column("audit_logs", sa.Column("actor_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True))
    op.add_column("audit_logs", sa.Column("target_id", sa.String(100), nullable=True))


def downgrade() -> None:
    # Drop columns from audit_logs
    op.drop_column("audit_logs", "target_id")
    op.drop_column("audit_logs", "actor_id")
    op.drop_column("audit_logs", "correlation_id")

    # Drop tables
    op.drop_table("dead_letter_queue")
    op.drop_table("outbox_events")