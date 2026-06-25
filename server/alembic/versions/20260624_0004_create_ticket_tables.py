"""Create support ticket tables."""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa


revision = "20260624_0004"
down_revision = "20260624_0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "support_ticket",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
        sa.Column("session_id", sa.Uuid(), nullable=False),
        sa.Column("subject", sa.String(length=255), nullable=False),
        sa.Column("summary", sa.Text(), nullable=True),
        sa.Column("status", sa.String(length=24), nullable=False, server_default="open"),
        sa.Column("priority", sa.String(length=16), nullable=False, server_default="normal"),
        sa.Column("queue_name", sa.String(length=64), nullable=False, server_default="general_support"),
        sa.Column("source", sa.String(length=24), nullable=False, server_default="chat"),
        sa.Column("handoff_reason", sa.Text(), nullable=True),
        sa.Column("latest_customer_message", sa.Text(), nullable=True),
        sa.Column("assigned_user_id", sa.Uuid(), nullable=True),
        sa.Column("extra_metadata", sa.JSON(), nullable=False, server_default=sa.text("'{}'::json")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["assigned_user_id"], ["app_user.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["session_id"], ["session.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenant.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("idx_support_ticket_tenant_id", "support_ticket", ["tenant_id"])
    op.create_index("idx_support_ticket_session_id", "support_ticket", ["session_id"])
    op.create_index("idx_support_ticket_status", "support_ticket", ["status"])
    op.create_index("idx_support_ticket_assigned_user_id", "support_ticket", ["assigned_user_id"])

    op.create_table(
        "ticket_activity",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("ticket_id", sa.Uuid(), nullable=False),
        sa.Column("actor_user_id", sa.Uuid(), nullable=True),
        sa.Column("activity_type", sa.String(length=32), nullable=False),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column("details", sa.JSON(), nullable=False, server_default=sa.text("'{}'::json")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["actor_user_id"], ["app_user.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["ticket_id"], ["support_ticket.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("idx_ticket_activity_ticket_id", "ticket_activity", ["ticket_id"])


def downgrade() -> None:
    op.drop_index("idx_ticket_activity_ticket_id", table_name="ticket_activity")
    op.drop_table("ticket_activity")
    op.drop_index("idx_support_ticket_assigned_user_id", table_name="support_ticket")
    op.drop_index("idx_support_ticket_status", table_name="support_ticket")
    op.drop_index("idx_support_ticket_session_id", table_name="support_ticket")
    op.drop_index("idx_support_ticket_tenant_id", table_name="support_ticket")
    op.drop_table("support_ticket")
