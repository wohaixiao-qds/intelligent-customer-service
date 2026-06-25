"""Create conversation summary table."""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op


revision = "20260625_0009"
down_revision = "20260624_0008"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "conversation_summary",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
        sa.Column("session_id", sa.Uuid(), nullable=False),
        sa.Column("summary_text", sa.Text(), nullable=False),
        sa.Column("summary_metadata", sa.JSON(), nullable=False, server_default=sa.text("'{}'::json")),
        sa.Column("source_message_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("last_message_order", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("summary_version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["session_id"], ["session.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenant.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("session_id", name="uq_conversation_summary_session_id"),
    )
    op.create_index("idx_conversation_summary_tenant_id", "conversation_summary", ["tenant_id"])
    op.create_index(
        "idx_conversation_summary_last_message_order",
        "conversation_summary",
        ["last_message_order"],
    )


def downgrade() -> None:
    op.drop_index(
        "idx_conversation_summary_last_message_order",
        table_name="conversation_summary",
    )
    op.drop_index("idx_conversation_summary_tenant_id", table_name="conversation_summary")
    op.drop_table("conversation_summary")
