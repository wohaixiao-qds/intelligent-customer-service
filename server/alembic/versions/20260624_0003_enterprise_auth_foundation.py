"""Add enterprise auth, tenant isolation, and audit tables."""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa


revision = "20260624_0003"
down_revision = "20260624_0002"
branch_labels = None
depends_on = None

DEFAULT_TENANT_ID = "11111111-1111-1111-1111-111111111111"


def upgrade() -> None:
    op.create_table(
        "tenant",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("slug", sa.String(length=64), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False, server_default="active"),
        sa.Column("settings", sa.JSON(), nullable=False, server_default=sa.text("'{}'::json")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("slug"),
    )

    op.create_table(
        "app_user",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("full_name", sa.String(length=120), nullable=False),
        sa.Column("password_salt", sa.String(length=64), nullable=False),
        sa.Column("password_hash", sa.String(length=128), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False, server_default="active"),
        sa.Column("last_login_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("extra_metadata", sa.JSON(), nullable=False, server_default=sa.text("'{}'::json")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("email"),
    )

    op.create_table(
        "tenant_membership",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("role", sa.String(length=24), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False, server_default="active"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenant.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["app_user.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("tenant_id", "user_id", name="uq_tenant_membership"),
    )

    op.create_table(
        "audit_log",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("tenant_id", sa.Uuid(), nullable=True),
        sa.Column("actor_user_id", sa.Uuid(), nullable=True),
        sa.Column("action", sa.String(length=80), nullable=False),
        sa.Column("resource_type", sa.String(length=48), nullable=False),
        sa.Column("resource_id", sa.String(length=64), nullable=True),
        sa.Column("result", sa.String(length=16), nullable=False, server_default="success"),
        sa.Column("details", sa.JSON(), nullable=False, server_default=sa.text("'{}'::json")),
        sa.Column("ip_address", sa.String(length=64), nullable=True),
        sa.Column("user_agent", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenant.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["actor_user_id"], ["app_user.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("idx_audit_log_tenant_id", "audit_log", ["tenant_id"])
    op.create_index("idx_audit_log_actor_user_id", "audit_log", ["actor_user_id"])
    op.create_index("idx_audit_log_created_at", "audit_log", ["created_at"])

    op.add_column("knowledge_document", sa.Column("tenant_id", sa.Uuid(), nullable=True))
    op.add_column("session", sa.Column("tenant_id", sa.Uuid(), nullable=True))

    op.execute(
        sa.text(
            f"""
            INSERT INTO tenant (id, name, slug, status, settings, created_at, updated_at)
            VALUES ('{DEFAULT_TENANT_ID}', 'Demo Enterprise', 'demo-enterprise', 'active', '{{}}'::json, now(), now())
            ON CONFLICT (slug) DO NOTHING
            """
        )
    )

    op.execute(sa.text(f"UPDATE knowledge_document SET tenant_id = '{DEFAULT_TENANT_ID}' WHERE tenant_id IS NULL"))
    op.execute(sa.text(f"UPDATE session SET tenant_id = '{DEFAULT_TENANT_ID}' WHERE tenant_id IS NULL"))

    op.alter_column("knowledge_document", "tenant_id", nullable=False)
    op.alter_column("session", "tenant_id", nullable=False)
    op.create_foreign_key(
        "fk_knowledge_document_tenant_id",
        "knowledge_document",
        "tenant",
        ["tenant_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_foreign_key(
        "fk_session_tenant_id",
        "session",
        "tenant",
        ["tenant_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_index("idx_knowledge_document_tenant_id", "knowledge_document", ["tenant_id"])
    op.create_index("idx_session_tenant_id", "session", ["tenant_id"])


def downgrade() -> None:
    op.drop_index("idx_session_tenant_id", table_name="session")
    op.drop_constraint("fk_session_tenant_id", "session", type_="foreignkey")
    op.drop_column("session", "tenant_id")
    op.drop_index("idx_knowledge_document_tenant_id", table_name="knowledge_document")
    op.drop_constraint("fk_knowledge_document_tenant_id", "knowledge_document", type_="foreignkey")
    op.drop_column("knowledge_document", "tenant_id")
    op.drop_index("idx_audit_log_created_at", table_name="audit_log")
    op.drop_index("idx_audit_log_actor_user_id", table_name="audit_log")
    op.drop_index("idx_audit_log_tenant_id", table_name="audit_log")
    op.drop_table("audit_log")
    op.drop_table("tenant_membership")
    op.drop_table("app_user")
    op.drop_table("tenant")
