import uuid
from datetime import datetime

from sqlalchemy import DateTime, Float, ForeignKey, PrimaryKeyConstraint
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TenantScopedMixin


class ValidationRecord(Base, TenantScopedMixin):
    """TimescaleDB hypertable partitioned on recorded_at.

    workload_run_id has no FK because WorkloadRun is itself a hypertable with a
    composite PK — PostgreSQL cannot FK to a partial unique key.
    """

    __tablename__ = "validation_records"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), default=uuid.uuid4)
    # no FK — see class docstring
    workload_run_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), nullable=False, index=True
    )
    recommendation_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("recommendations.id"),
        nullable=False,
        index=True,
    )
    variance_co2e: Mapped[float] = mapped_column(Float, nullable=False)
    variance_cost: Mapped[float] = mapped_column(Float, nullable=False)
    variance_latency: Mapped[float] = mapped_column(Float, nullable=False)
    recorded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )

    __table_args__ = (PrimaryKeyConstraint("id", "recorded_at"),)
