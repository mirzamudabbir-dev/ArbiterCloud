"""Add FK constraints from group_recommendations/group_data_requests to workload_groups.

Revision ID: 0013
Revises: 0012
Create Date: 2026-06-23 00:00:00.000000

Migration 0012 added group_id columns without referential integrity.
This migration retrofits the FK constraints so cascade-deletes work correctly.
The 'cancelled' status requires no schema change (status is String(30)).
"""
from collections.abc import Sequence

from alembic import op

revision: str = "0013"
down_revision: str | None = "0012"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_foreign_key(
        "fk_group_recommendations_group_id",
        "group_recommendations",
        "workload_groups",
        ["group_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_foreign_key(
        "fk_group_data_requests_group_id",
        "group_data_requests",
        "workload_groups",
        ["group_id"],
        ["id"],
        ondelete="CASCADE",
    )


def downgrade() -> None:
    op.drop_constraint(
        "fk_group_data_requests_group_id", "group_data_requests", type_="foreignkey"
    )
    op.drop_constraint(
        "fk_group_recommendations_group_id", "group_recommendations", type_="foreignkey"
    )
