"""Add workloads.external_ref for pod-sync upsert lookups (§IND-8).

Revision ID: 0010
Revises: 0009
Create Date: 2026-06-11 00:00:00.000000

"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0010"
down_revision: str | None = "0009"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "workloads",
        sa.Column("external_ref", sa.String(255), nullable=True),
    )
    op.create_index("ix_workloads_external_ref", "workloads", ["external_ref"])


def downgrade() -> None:
    op.drop_index("ix_workloads_external_ref", table_name="workloads")
    op.drop_column("workloads", "external_ref")
