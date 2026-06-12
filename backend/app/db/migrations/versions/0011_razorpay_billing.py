"""Rename Subscription Stripe columns to Razorpay (§IND-9, step 21 rework).

Stripe is unavailable in India; the billing adapter switched to Razorpay.

Revision ID: 0011
Revises: 0010
Create Date: 2026-06-12 00:00:00.000000

"""
from collections.abc import Sequence

from alembic import op

revision: str = "0011"
down_revision: str | None = "0010"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.alter_column(
        "subscriptions", "stripe_customer_id", new_column_name="razorpay_customer_id"
    )
    op.alter_column(
        "subscriptions", "stripe_subscription_id", new_column_name="razorpay_subscription_id"
    )


def downgrade() -> None:
    op.alter_column(
        "subscriptions", "razorpay_customer_id", new_column_name="stripe_customer_id"
    )
    op.alter_column(
        "subscriptions", "razorpay_subscription_id", new_column_name="stripe_subscription_id"
    )
