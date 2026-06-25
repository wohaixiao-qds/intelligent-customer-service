"""Create knowledge tables."""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa
from pgvector.sqlalchemy import Vector


revision = "20260624_0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")

    op.create_table(
        "knowledge_document",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("category", sa.String(length=32), nullable=False),
        sa.Column("tags", sa.JSON(), nullable=False, server_default=sa.text("'[]'::json")),
        sa.Column("source", sa.String(length=255), nullable=False),
        sa.Column("source_ref", sa.String(length=255), nullable=True),
        sa.Column("status", sa.String(length=16), nullable=False, server_default="draft"),
        sa.Column("priority", sa.Integer(), nullable=False, server_default="50"),
        sa.Column("effective_from", sa.DateTime(timezone=True), nullable=True),
        sa.Column("effective_to", sa.DateTime(timezone=True), nullable=True),
        sa.Column("current_version_id", sa.Uuid(), nullable=True),
        sa.Column("owner", sa.String(length=64), nullable=True),
        sa.Column("extra_metadata", sa.JSON(), nullable=False, server_default=sa.text("'{}'::json")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_table(
        "knowledge_version",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("document_id", sa.Uuid(), nullable=False),
        sa.Column("version", sa.String(length=32), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("change_summary", sa.Text(), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["document_id"], ["knowledge_document.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("document_id", "version", name="uq_knowledge_version_document_version"),
    )

    op.create_foreign_key(
        "fk_knowledge_document_current_version",
        "knowledge_document",
        "knowledge_version",
        ["current_version_id"],
        ["id"],
    )

    op.create_table(
        "knowledge_chunk",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("document_id", sa.Uuid(), nullable=False),
        sa.Column("version_id", sa.Uuid(), nullable=False),
        sa.Column("chunk_index", sa.Integer(), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("summary", sa.Text(), nullable=True),
        sa.Column("keywords", sa.JSON(), nullable=False, server_default=sa.text("'[]'::json")),
        sa.Column("token_count", sa.Integer(), nullable=True),
        sa.Column("embedding", Vector(dim=1536), nullable=True),
        sa.Column("extra_metadata", sa.JSON(), nullable=False, server_default=sa.text("'{}'::json")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["document_id"], ["knowledge_document.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["version_id"], ["knowledge_version.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_index("idx_knowledge_document_category", "knowledge_document", ["category"])
    op.create_index("idx_knowledge_document_status", "knowledge_document", ["status"])
    op.create_index("idx_knowledge_document_updated_at", "knowledge_document", ["updated_at"])
    op.create_index("idx_knowledge_version_document_id", "knowledge_version", ["document_id"])
    op.create_index("idx_knowledge_version_is_active", "knowledge_version", ["is_active"])
    op.create_index("idx_knowledge_chunk_document_id", "knowledge_chunk", ["document_id"])
    op.create_index("idx_knowledge_chunk_version_id", "knowledge_chunk", ["version_id"])


def downgrade() -> None:
    op.drop_index("idx_knowledge_chunk_version_id", table_name="knowledge_chunk")
    op.drop_index("idx_knowledge_chunk_document_id", table_name="knowledge_chunk")
    op.drop_table("knowledge_chunk")
    op.drop_constraint("fk_knowledge_document_current_version", "knowledge_document", type_="foreignkey")
    op.drop_index("idx_knowledge_version_is_active", table_name="knowledge_version")
    op.drop_index("idx_knowledge_version_document_id", table_name="knowledge_version")
    op.drop_table("knowledge_version")
    op.drop_index("idx_knowledge_document_updated_at", table_name="knowledge_document")
    op.drop_index("idx_knowledge_document_status", table_name="knowledge_document")
    op.drop_index("idx_knowledge_document_category", table_name="knowledge_document")
    op.drop_table("knowledge_document")
