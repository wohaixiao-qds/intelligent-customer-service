"""Create feedback table."""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op


revision = "20260624_0008"
down_revision = "20260624_0007"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "feedback",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("session_id", sa.Uuid(), nullable=False),
        sa.Column("response_log_id", sa.Uuid(), nullable=False),
        sa.Column("feedback_type", sa.String(length=16), nullable=False),
        sa.Column("comment", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["response_log_id"], ["response_log.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["session_id"], ["session.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("idx_feedback_session_id", "feedback", ["session_id"])
    op.create_index("idx_feedback_response_log_id", "feedback", ["response_log_id"])


def downgrade() -> None:
    op.drop_index("idx_feedback_response_log_id", table_name="feedback")
    op.drop_index("idx_feedback_session_id", table_name="feedback")
    op.drop_table("feedback")
