"""Add avg_gco2_per_kwh to regions table and backfill seeded values.

Revision ID: 0008
Revises: 0007
Create Date: 2026-06-09 00:00:00.000000

"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0008"
down_revision: str | None = "0007"
branch_labels: Sequence[str] | None = None
depends_on: Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "regions",
        sa.Column("avg_gco2_per_kwh", sa.Float(), nullable=False, server_default="380.0"),
    )
    op.execute("""
        UPDATE regions SET avg_gco2_per_kwh = CASE code
            WHEN 'us-east-1'      THEN 380
            WHEN 'us-west-2'      THEN 100
            WHEN 'eu-west-1'      THEN 280
            WHEN 'eu-north-1'     THEN 40
            WHEN 'ap-northeast-1' THEN 470
            WHEN 'ap-southeast-1' THEN 430
            WHEN 'sa-east-1'      THEN 90
            WHEN 'ca-central-1'   THEN 30
            ELSE 380
        END
    """)


def downgrade() -> None:
    op.drop_column("regions", "avg_gco2_per_kwh")
