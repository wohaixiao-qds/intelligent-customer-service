"""Resize knowledge_chunk.embedding to bge-small-zh (512 dim).

pgvector 无法直接 ALTER 维度，需 drop + recreate 列；旧向量由
scripts/reindex_embeddings.py 用新模型重新生成。
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa
from pgvector.sqlalchemy import Vector


revision = "20260625_0010"
down_revision = "20260625_0009"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_column("knowledge_chunk", "embedding")
    op.add_column(
        "knowledge_chunk",
        sa.Column("embedding", Vector(dim=512), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("knowledge_chunk", "embedding")
    op.add_column(
        "knowledge_chunk",
        sa.Column("embedding", Vector(dim=1536), nullable=True),
    )
