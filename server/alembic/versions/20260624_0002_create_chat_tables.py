"""Create chat and trace tables."""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa


revision = "20260624_0002"
down_revision = "20260624_0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "session",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.String(length=64), nullable=True),
        sa.Column("channel", sa.String(length=32), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False, server_default="active"),
        sa.Column("summary", sa.Text(), nullable=True),
        sa.Column("extra_metadata", sa.JSON(), nullable=False, server_default=sa.text("'{}'::json")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("idx_session_user_id", "session", ["user_id"])
    op.create_index("idx_session_created_at", "session", ["created_at"])

    op.create_table(
        "message",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("session_id", sa.Uuid(), nullable=False),
        sa.Column("role", sa.String(length=16), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("message_order", sa.Integer(), nullable=False),
        sa.Column("extra_metadata", sa.JSON(), nullable=False, server_default=sa.text("'{}'::json")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["session_id"], ["session.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("idx_message_session_id", "message", ["session_id"])
    op.create_index("idx_message_session_order", "message", ["session_id", "message_order"])

    op.create_table(
        "retrieval_log",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("session_id", sa.Uuid(), nullable=False),
        sa.Column("query", sa.Text(), nullable=False),
        sa.Column("normalized_query", sa.Text(), nullable=True),
        sa.Column("intent", sa.String(length=32), nullable=False),
        sa.Column("filters", sa.JSON(), nullable=False, server_default=sa.text("'{}'::json")),
        sa.Column("retrieval_confidence", sa.Numeric(5, 4), nullable=True),
        sa.Column("retrieval_reason", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["session_id"], ["session.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("idx_retrieval_log_session_id", "retrieval_log", ["session_id"])

    op.create_table(
        "retrieval_log_chunk",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("retrieval_log_id", sa.Uuid(), nullable=False),
        sa.Column("chunk_id", sa.Uuid(), nullable=False),
        sa.Column("rank", sa.Integer(), nullable=False),
        sa.Column("score", sa.Numeric(8, 6), nullable=False),
        sa.Column("source_type", sa.String(length=16), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["chunk_id"], ["knowledge_chunk.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["retrieval_log_id"], ["retrieval_log.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_table(
        "response_log",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("session_id", sa.Uuid(), nullable=False),
        sa.Column("draft_answer", sa.Text(), nullable=True),
        sa.Column("final_answer", sa.Text(), nullable=False),
        sa.Column("confidence", sa.Numeric(5, 4), nullable=True),
        sa.Column("action", sa.String(length=16), nullable=False),
        sa.Column("risk_level", sa.String(length=16), nullable=True),
        sa.Column("risk_tags", sa.JSON(), nullable=False, server_default=sa.text("'[]'::json")),
        sa.Column("suggested_next_action", sa.String(length=32), nullable=True),
        sa.Column("extra_metadata", sa.JSON(), nullable=False, server_default=sa.text("'{}'::json")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["session_id"], ["session.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("idx_response_log_session_id", "response_log", ["session_id"])

    op.create_table(
        "response_citation",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("response_log_id", sa.Uuid(), nullable=False),
        sa.Column("chunk_id", sa.Uuid(), nullable=False),
        sa.Column("citation_order", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["chunk_id"], ["knowledge_chunk.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["response_log_id"], ["response_log.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_table(
        "trace_node_log",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("session_id", sa.Uuid(), nullable=False),
        sa.Column("node_name", sa.String(length=64), nullable=False),
        sa.Column("input_summary", sa.JSON(), nullable=False, server_default=sa.text("'{}'::json")),
        sa.Column("output_summary", sa.JSON(), nullable=False, server_default=sa.text("'{}'::json")),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("duration_ms", sa.Integer(), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["session_id"], ["session.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("idx_trace_node_log_session_id", "trace_node_log", ["session_id"])


def downgrade() -> None:
    op.drop_index("idx_trace_node_log_session_id", table_name="trace_node_log")
    op.drop_table("trace_node_log")
    op.drop_table("response_citation")
    op.drop_index("idx_response_log_session_id", table_name="response_log")
    op.drop_table("response_log")
    op.drop_table("retrieval_log_chunk")
    op.drop_index("idx_retrieval_log_session_id", table_name="retrieval_log")
    op.drop_table("retrieval_log")
    op.drop_index("idx_message_session_order", table_name="message")
    op.drop_index("idx_message_session_id", table_name="message")
    op.drop_table("message")
    op.drop_index("idx_session_created_at", table_name="session")
    op.drop_index("idx_session_user_id", table_name="session")
    op.drop_table("session")
