"""Create tool call log table."""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op


revision = "20260624_0006"
down_revision = "20260624_0005"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "tool_call_log",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("session_id", sa.Uuid(), nullable=False),
        sa.Column("response_log_id", sa.Uuid(), nullable=True),
        sa.Column("tool_name", sa.String(length=64), nullable=False),
        sa.Column("arguments", sa.JSON(), nullable=False, server_default=sa.text("'{}'::json")),
        sa.Column("result_status", sa.String(length=24), nullable=True),
        sa.Column(
            "result_payload",
            sa.JSON(),
            nullable=False,
            server_default=sa.text("'{}'::json"),
        ),
        sa.Column("error_code", sa.String(length=64), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("iteration_index", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["session_id"], ["session.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["response_log_id"], ["response_log.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("idx_tool_call_log_session_id", "tool_call_log", ["session_id"])
    op.create_index("idx_tool_call_log_response_log_id", "tool_call_log", ["response_log_id"])


def downgrade() -> None:
    op.drop_index("idx_tool_call_log_response_log_id", table_name="tool_call_log")
    op.drop_index("idx_tool_call_log_session_id", table_name="tool_call_log")
    op.drop_table("tool_call_log")
