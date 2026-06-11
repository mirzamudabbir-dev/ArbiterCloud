"""Add individual-account support: account_type, external account links, subscriptions.

Revision ID: 0009
Revises: 0008
Create Date: 2026-06-10 00:00:00.000000

"""
import uuid
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import UUID

revision: str = "0009"
down_revision: str | None = "0008"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "tenants",
        sa.Column(
            "account_type", sa.String(20), nullable=False, server_default="organization"
        ),
    )

    op.create_table(
        "external_account_links",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "tenant_id",
            UUID(as_uuid=True),
            sa.ForeignKey("tenants.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("provider", sa.String(30), nullable=False),
        sa.Column("external_account_id", sa.String(255), nullable=False),
        sa.Column("encrypted_credential", sa.Text(), nullable=False),
        sa.Column("status", sa.String(20), nullable=False, server_default="connected"),
        sa.Column("last_synced_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_sync_error", sa.String(512), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
    )
    op.create_index(
        "ix_external_account_links_tenant_id", "external_account_links", ["tenant_id"]
    )
    op.create_index(
        "uq_external_account_links_tenant_provider",
        "external_account_links",
        ["tenant_id", "provider"],
        unique=True,
    )

    op.create_table(
        "subscriptions",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "tenant_id",
            UUID(as_uuid=True),
            sa.ForeignKey("tenants.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("stripe_customer_id", sa.String(255), nullable=False),
        sa.Column("stripe_subscription_id", sa.String(255), nullable=True),
        sa.Column("plan", sa.String(20), nullable=False),
        sa.Column("status", sa.String(20), nullable=False, server_default="incomplete"),
        sa.Column("current_period_end", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
    )
    op.create_index("ix_subscriptions_tenant_id", "subscriptions", ["tenant_id"])
    op.create_index(
        "uq_subscriptions_tenant_id", "subscriptions", ["tenant_id"], unique=True
    )

    models = sa.table(
        "models",
        sa.column("id", UUID(as_uuid=True)),
        sa.column("name", sa.String),
        sa.column("family", sa.String),
        sa.column("architecture", sa.String),
        sa.column("parameter_count", sa.BigInteger),
        sa.column("framework", sa.String),
        sa.column("default_precision", sa.String),
        sa.column("created_at", sa.DateTime(timezone=True)),
        sa.column("updated_at", sa.DateTime(timezone=True)),
    )
    op.execute(
        models.insert().values(
            id=uuid.uuid4(),
            name="unidentified-workload",
            family="unknown",
            architecture="unknown",
            parameter_count=0,
            framework="unknown",
            default_precision="fp16",
            created_at=sa.func.now(),
            updated_at=sa.func.now(),
        )
    )


def downgrade() -> None:
    op.execute("DELETE FROM models WHERE name = 'unidentified-workload'")
    op.drop_index("uq_subscriptions_tenant_id", table_name="subscriptions")
    op.drop_index("ix_subscriptions_tenant_id", table_name="subscriptions")
    op.drop_table("subscriptions")
    op.drop_index(
        "uq_external_account_links_tenant_provider", table_name="external_account_links"
    )
    op.drop_index("ix_external_account_links_tenant_id", table_name="external_account_links")
    op.drop_table("external_account_links")
    op.drop_column("tenants", "account_type")
