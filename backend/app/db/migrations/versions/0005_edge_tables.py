"""Add edge node tables: edge_nodes, edge_heartbeats (hypertable), edge_workload_assignments.

Revision ID: 0005
Revises: 0004
Create Date: 2026-05-10 00:00:00.000000

"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, UUID

revision: str = "0005"
down_revision: str | None = "0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "edge_nodes",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "tenant_id",
            UUID(as_uuid=True),
            sa.ForeignKey("tenants.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("location", sa.String(255), nullable=False),
        sa.Column("region_code", sa.String(50), nullable=False),
        sa.Column("status", sa.String(20), nullable=False, server_default="online"),
        sa.Column("hardware_profile", JSONB, nullable=False, server_default="[]"),
        sa.Column("last_heartbeat_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "registered_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("api_key_hash", sa.String(255), nullable=False),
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
    op.create_index("ix_edge_nodes_region_code", "edge_nodes", ["region_code"])
    op.create_index(
        "ix_edge_nodes_tenant_status", "edge_nodes", ["tenant_id", "status"]
    )

    op.create_table(
        "edge_heartbeats",
        sa.Column("id", UUID(as_uuid=True), nullable=False),
        sa.Column(
            "node_id",
            UUID(as_uuid=True),
            sa.ForeignKey("edge_nodes.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("received_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("available_capacity_pct", sa.Float, nullable=False),
        sa.Column("current_load_pct", sa.Float, nullable=False),
        sa.Column(
            "active_workload_ids",
            ARRAY(UUID(as_uuid=True)),
            nullable=False,
            server_default="{}",
        ),
        sa.Column("metrics", JSONB, nullable=False, server_default="{}"),
        sa.PrimaryKeyConstraint("id", "received_at"),
    )
    op.execute("SELECT create_hypertable('edge_heartbeats', 'received_at')")
    op.create_index(
        "ix_edge_heartbeats_node_received",
        "edge_heartbeats",
        ["node_id", "received_at"],
    )

    op.create_table(
        "edge_workload_assignments",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "tenant_id",
            UUID(as_uuid=True),
            sa.ForeignKey("tenants.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column(
            "workload_id",
            UUID(as_uuid=True),
            sa.ForeignKey("workloads.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column(
            "node_id",
            UUID(as_uuid=True),
            sa.ForeignKey("edge_nodes.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column(
            "assigned_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("status", sa.String(20), nullable=False, server_default="assigned"),
        sa.Column("result_reported_at", sa.DateTime(timezone=True), nullable=True),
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
        "ix_edge_assignments_node_status",
        "edge_workload_assignments",
        ["node_id", "status"],
    )


def downgrade() -> None:
    op.drop_table("edge_workload_assignments")
    op.drop_table("edge_heartbeats")
    op.drop_table("edge_nodes")
