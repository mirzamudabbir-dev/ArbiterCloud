import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.enums import WorkloadGroupStatus
from app.models.base import Base, TenantScopedMixin, TimestampMixin


class WorkloadGroup(Base, TenantScopedMixin, TimestampMixin):
    __tablename__ = "workload_groups"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    sharding_strategy: Mapped[str] = mapped_column(String(50), nullable=False)
    shard_count: Mapped[int] = mapped_column(Integer, nullable=False)
    co_location_required: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    shared_sla: Mapped[dict[str, object]] = mapped_column(JSONB, nullable=False, default=dict)
    status: Mapped[str] = mapped_column(
        String(30), nullable=False, default=WorkloadGroupStatus.COLLECTING
    )
    group_confidence: Mapped[float | None] = mapped_column(Float, nullable=True)


class GroupRecommendation(Base, TenantScopedMixin, TimestampMixin):
    __tablename__ = "group_recommendations"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    group_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("workload_groups.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    # {hardware_id, region, precision, scheduled_at} — applies to all shards if co-located
    config: Mapped[dict[str, object]] = mapped_column(JSONB, nullable=False)
    # populated only when co_location_required=False (not implemented in v1)
    per_shard_configs: Mapped[dict[str, object] | None] = mapped_column(JSONB, nullable=True)
    predicted_total_cost_usd: Mapped[float] = mapped_column(Float, nullable=False)
    predicted_total_co2e_kg: Mapped[float] = mapped_column(Float, nullable=False)
    predicted_total_egress_cost_usd: Mapped[float] = mapped_column(Float, nullable=False)
    confidence: Mapped[float] = mapped_column(Float, nullable=False)
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    naive_default_baseline: Mapped[dict[str, object]] = mapped_column(JSONB, nullable=False)
    counterfactual_alternatives: Mapped[dict[str, object]] = mapped_column(
        JSONB, nullable=False, default=dict
    )
    generated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class GroupDataRequest(Base, TenantScopedMixin, TimestampMixin):
    __tablename__ = "group_data_requests"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    group_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("workload_groups.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    reason: Mapped[str] = mapped_column(String(100), nullable=False)
    suggested_action: Mapped[str] = mapped_column(String(100), nullable=False)
    blocking_shard_index: Mapped[int | None] = mapped_column(Integer, nullable=True)
    details: Mapped[dict[str, object]] = mapped_column(JSONB, nullable=False, default=dict)
