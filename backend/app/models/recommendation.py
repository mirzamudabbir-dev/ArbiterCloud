import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TenantScopedMixin, TimestampMixin


class Recommendation(Base, TenantScopedMixin, TimestampMixin):
    __tablename__ = "recommendations"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    workload_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("workloads.id"), nullable=False, index=True
    )
    rank: Mapped[int] = mapped_column(Integer, nullable=False)
    # {hardware_id, region, scheduled_at, precision}
    config: Mapped[dict[str, object]] = mapped_column(JSONB, nullable=False)
    predicted_co2e_kg: Mapped[float] = mapped_column(Float, nullable=False)
    predicted_cost_usd: Mapped[float] = mapped_column(Float, nullable=False)
    predicted_egress_cost_usd: Mapped[float] = mapped_column(Float, nullable=False)
    predicted_latency_ms: Mapped[float] = mapped_column(Float, nullable=False)
    confidence: Mapped[float] = mapped_column(Float, nullable=False)
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    # required — savings are computed relative to this
    naive_default_baseline: Mapped[dict[str, object]] = mapped_column(
        JSONB, nullable=False
    )
    counterfactual_alternatives: Mapped[dict[str, object]] = mapped_column(
        JSONB, nullable=False, default=dict
    )
    generated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )


class DataRequest(Base, TenantScopedMixin, TimestampMixin):
    """Issued instead of a Recommendation when confidence is below tenant threshold."""

    __tablename__ = "data_requests"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    workload_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("workloads.id"), nullable=False, index=True
    )
    reason: Mapped[str] = mapped_column(String(100), nullable=False)
    suggested_action: Mapped[str] = mapped_column(String(100), nullable=False)
    blocking_recommendation: Mapped[bool] = mapped_column(Boolean, nullable=False)
