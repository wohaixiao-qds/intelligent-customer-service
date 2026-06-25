"""Create conversation state table."""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa


revision = "20260624_0005"
down_revision = "20260624_0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "conversation_state",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
        sa.Column("session_id", sa.Uuid(), nullable=False),
        sa.Column("conversation_stage", sa.String(length=24), nullable=False, server_default="new"),
        sa.Column("intent", sa.String(length=32), nullable=True),
        sa.Column("scenario", sa.String(length=64), nullable=True),
        sa.Column("resolved_facts", sa.JSON(), nullable=False, server_default=sa.text("'{}'::json")),
        sa.Column("slots", sa.JSON(), nullable=False, server_default=sa.text("'{}'::json")),
        sa.Column("missing_slots", sa.JSON(), nullable=False, server_default=sa.text("'[]'::json")),
        sa.Column("last_decision", sa.String(length=24), nullable=True),
        sa.Column("last_tool_results", sa.JSON(), nullable=False, server_default=sa.text("'[]'::json")),
        sa.Column("extra_metadata", sa.JSON(), nullable=False, server_default=sa.text("'{}'::json")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["session_id"], ["session.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenant.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("session_id", name="uq_conversation_state_session_id"),
    )
    op.create_index("idx_conversation_state_tenant_id", "conversation_state", ["tenant_id"])
    op.create_index("idx_conversation_state_intent", "conversation_state", ["intent"])


def downgrade() -> None:
    op.drop_index("idx_conversation_state_intent", table_name="conversation_state")
    op.drop_index("idx_conversation_state_tenant_id", table_name="conversation_state")
    op.drop_table("conversation_state")
