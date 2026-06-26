"""Add workload_groups, group_recommendations, group_data_requests tables;
extend workloads with group_id and shard_index (§5.5 v2 portfolio scheduling).

Revision ID: 0012
Revises: 0011
Create Date: 2026-06-23 00:00:00.000000

"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0012"
down_revision: str | None = "0011"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "workload_groups",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "tenant_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("tenants.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("sharding_strategy", sa.String(50), nullable=False),
        sa.Column("shard_count", sa.Integer, nullable=False),
        sa.Column("co_location_required", sa.Boolean, nullable=False, server_default="true"),
        sa.Column("shared_sla", postgresql.JSONB, nullable=False, server_default="{}"),
        sa.Column("status", sa.String(30), nullable=False, server_default="collecting"),
        sa.Column("group_confidence", sa.Float, nullable=True),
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
        "ix_workload_groups_tenant_status",
        "workload_groups",
        ["tenant_id", "status"],
    )

    op.add_column(
        "workloads",
        sa.Column(
            "group_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("workload_groups.id", ondelete="CASCADE"),
            nullable=True,
        ),
    )
    op.add_column("workloads", sa.Column("shard_index", sa.Integer, nullable=True))
    op.create_index("ix_workloads_group_id_shard_index", "workloads", ["group_id", "shard_index"])

    op.create_table(
        "group_recommendations",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "tenant_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("tenants.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("group_id", postgresql.UUID(as_uuid=True), nullable=False, index=True),
        sa.Column("config", postgresql.JSONB, nullable=False),
        sa.Column("per_shard_configs", postgresql.JSONB, nullable=True),
        sa.Column("predicted_total_cost_usd", sa.Float, nullable=False),
        sa.Column("predicted_total_co2e_kg", sa.Float, nullable=False),
        sa.Column("predicted_total_egress_cost_usd", sa.Float, nullable=False),
        sa.Column("confidence", sa.Float, nullable=False),
        sa.Column("explanation", sa.Text, nullable=False),
        sa.Column("naive_default_baseline", postgresql.JSONB, nullable=False),
        sa.Column(
            "counterfactual_alternatives",
            postgresql.JSONB,
            nullable=False,
            server_default="{}",
        ),
        sa.Column("generated_at", sa.DateTime(timezone=True), nullable=False),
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

    op.create_table(
        "group_data_requests",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "tenant_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("tenants.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("group_id", postgresql.UUID(as_uuid=True), nullable=False, index=True),
        sa.Column("reason", sa.String(100), nullable=False),
        sa.Column("suggested_action", sa.String(100), nullable=False),
        sa.Column("blocking_shard_index", sa.Integer, nullable=True),
        sa.Column("details", postgresql.JSONB, nullable=False, server_default="{}"),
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


def downgrade() -> None:
    op.drop_table("group_data_requests")
    op.drop_table("group_recommendations")
    op.drop_index("ix_workloads_group_id_shard_index", table_name="workloads")
    op.drop_column("workloads", "shard_index")
    op.drop_column("workloads", "group_id")
    op.drop_index("ix_workload_groups_tenant_status", table_name="workload_groups")
    op.drop_table("workload_groups")
