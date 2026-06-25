"""Add retrieval log metadata for enterprise RAG observability."""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op


revision = "20260624_0007"
down_revision = "20260624_0006"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "retrieval_log",
        sa.Column(
            "extra_metadata",
            sa.JSON(),
            nullable=False,
            server_default=sa.text("'{}'::json"),
        ),
    )


def downgrade() -> None:
    op.drop_column("retrieval_log", "extra_metadata")
