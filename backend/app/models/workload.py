import uuid
from datetime import datetime

from sqlalchemy import DateTime, Float, ForeignKey, Integer, PrimaryKeyConstraint, String
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.enums import ProfileSource, WorkloadStatus
from app.models.base import Base, TenantScopedMixin, TimestampMixin


class Workload(Base, TenantScopedMixin, TimestampMixin):
    __tablename__ = "workloads"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    workload_class: Mapped[str] = mapped_column(String(50), nullable=False)
    model_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("models.id"), nullable=False
    )
    framework: Mapped[str] = mapped_column(String(100), nullable=False)
    status: Mapped[str] = mapped_column(
        String(30), nullable=False, default=WorkloadStatus.PENDING
    )
    submitted_config: Mapped[dict[str, object]] = mapped_column(JSONB, nullable=False)
    sla: Mapped[dict[str, object]] = mapped_column(JSONB, nullable=False)
    data_location: Mapped[str] = mapped_column(String(100), nullable=False)
    data_size_gb: Mapped[float] = mapped_column(Float, nullable=False)
    allowed_regions: Mapped[list[str]] = mapped_column(
        ARRAY(String()), nullable=False, default=list
    )
    # column named "metadata" but attr is "meta" to avoid shadowing Base.metadata
    meta: Mapped[dict[str, object]] = mapped_column(
        "metadata", JSONB, nullable=False, default=dict
    )
    # External provider's pod/instance id (§IND-8) — set for pod-synced workloads,
    # used as the upsert key during sync. NULL for workloads submitted directly.
    external_ref: Mapped[str | None] = mapped_column(String(255), nullable=True, index=True)
    # WorkloadGroup membership — null for standalone (ungrouped) workloads.
    group_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("workload_groups.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    shard_index: Mapped[int | None] = mapped_column(Integer, nullable=True)


class WorkloadProfile(Base, TenantScopedMixin, TimestampMixin):
    __tablename__ = "workload_profiles"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    workload_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("workloads.id"), nullable=False, index=True
    )
    estimated_energy_kwh: Mapped[float] = mapped_column(Float, nullable=False)
    estimated_co2e_kg: Mapped[float] = mapped_column(Float, nullable=False)
    estimated_cost_usd: Mapped[float] = mapped_column(Float, nullable=False)
    estimated_egress_cost_usd: Mapped[float] = mapped_column(Float, nullable=False)
    confidence: Mapped[float] = mapped_column(Float, nullable=False)
    source: Mapped[str] = mapped_column(
        String(30), nullable=False, default=ProfileSource.FALLBACK
    )
    # no FK — referenced profile may not exist in catalog yet
    similarity_neighbor_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), nullable=True
    )


class WorkloadRun(Base, TenantScopedMixin):
    """TimescaleDB hypertable partitioned on started_at.

    Composite PK (id, started_at) satisfies TimescaleDB's requirement that the
    partition column appears in every unique constraint.
    No TimestampMixin — started_at/finished_at are the canonical time fields here.
    """

    __tablename__ = "workload_runs"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), default=uuid.uuid4)
    workload_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("workloads.id"), nullable=False, index=True
    )
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    finished_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    actual_energy_kwh: Mapped[float | None] = mapped_column(Float, nullable=True)
    actual_co2e_kg: Mapped[float | None] = mapped_column(Float, nullable=True)
    actual_cost_usd: Mapped[float | None] = mapped_column(Float, nullable=True)
    actual_egress_cost_usd: Mapped[float | None] = mapped_column(Float, nullable=True)
    actual_latency_ms: Mapped[float | None] = mapped_column(Float, nullable=True)
    hardware_used: Mapped[str] = mapped_column(String(100), nullable=False)
    region: Mapped[str] = mapped_column(String(50), nullable=False)

    __table_args__ = (PrimaryKeyConstraint("id", "started_at"),)
