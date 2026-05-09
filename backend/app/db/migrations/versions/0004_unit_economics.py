"""Add unit economics tables: business_metrics, outcome_events (hypertable), cost_attributions.

Revision ID: 0004
Revises: 0003
Create Date: 2026-05-09 00:00:00.000000

"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB, UUID

revision: str = "0004"
down_revision: str | None = "0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "business_metrics",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "tenant_id",
            UUID(as_uuid=True),
            sa.ForeignKey("tenants.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("unit", sa.String(100), nullable=False),
        sa.Column("description", sa.Text, nullable=False, server_default=""),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.UniqueConstraint("tenant_id", "name", name="uq_business_metrics_tenant_name"),
    )

    op.create_table(
        "outcome_events",
        sa.Column("id", UUID(as_uuid=True), nullable=False),
        sa.Column(
            "tenant_id",
            UUID(as_uuid=True),
            sa.ForeignKey("tenants.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column(
            "metric_id",
            UUID(as_uuid=True),
            sa.ForeignKey("business_metrics.id"),
            nullable=False,
            index=True,
        ),
        sa.Column("workload_run_id", UUID(as_uuid=True), nullable=True, index=True),
        sa.Column("external_id", sa.String(255), nullable=True),
        sa.Column("value", sa.Float, nullable=False),
        sa.Column("metadata", JSONB, nullable=False, server_default="{}"),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id", "occurred_at"),
    )
    op.execute("SELECT create_hypertable('outcome_events', 'occurred_at')")
    op.create_index(
        "ix_outcome_events_metric_occurred", "outcome_events", ["metric_id", "occurred_at"]
    )

    op.create_table(
        "cost_attributions",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "tenant_id",
            UUID(as_uuid=True),
            sa.ForeignKey("tenants.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column(
            "metric_id",
            UUID(as_uuid=True),
            sa.ForeignKey("business_metrics.id"),
            nullable=False,
            index=True,
        ),
        sa.Column("period_start", sa.DateTime(timezone=True), nullable=False),
        sa.Column("period_end", sa.DateTime(timezone=True), nullable=False),
        sa.Column("total_cost_usd", sa.Float, nullable=False),
        sa.Column("total_co2e_kg", sa.Float, nullable=False),
        sa.Column("total_outcome_value", sa.Float, nullable=False),
        sa.Column("cost_per_unit", sa.Float, nullable=False),
        sa.Column("co2e_per_unit", sa.Float, nullable=False),
        sa.Column("workload_count", sa.Integer, nullable=False),
        sa.Column("computed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.UniqueConstraint(
            "tenant_id", "metric_id", "period_start",
            name="uq_cost_attribution_tenant_metric_period",
        ),
    )


def downgrade() -> None:
    op.drop_table("cost_attributions")
    op.drop_table("outcome_events")
    op.drop_table("business_metrics")
