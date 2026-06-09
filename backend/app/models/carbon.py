import uuid
from datetime import datetime

from sqlalchemy import DateTime, Float, PrimaryKeyConstraint, String
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin


class Region(Base, TimestampMixin):
    __tablename__ = "regions"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    code: Mapped[str] = mapped_column(String(50), nullable=False, unique=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    country: Mapped[str] = mapped_column(String(100), nullable=False)
    grid_zone: Mapped[str] = mapped_column(String(100), nullable=False)
    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, nullable=False)
    # {destination_region_code: cost_per_gb}
    egress_cost_per_gb: Mapped[dict[str, object]] = mapped_column(
        JSONB, nullable=False, default=dict
    )
    avg_gco2_per_kwh: Mapped[float] = mapped_column(Float, nullable=False, server_default="380.0")


class CarbonIntensitySample(Base):
    """TimescaleDB hypertable partitioned on timestamp.

    No TenantScopedMixin — carbon data is global, readable by all tenants.
    Composite PK (id, timestamp) satisfies TimescaleDB's unique-constraint rule.
    No FK from non-hypertable tables references this table directly.
    """

    __tablename__ = "carbon_intensity_samples"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), default=uuid.uuid4)
    region_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), nullable=False, index=True
    )
    timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    gco2_per_kwh: Mapped[float] = mapped_column(Float, nullable=False)
    type: Mapped[str] = mapped_column(String(20), nullable=False)
    source: Mapped[str] = mapped_column(String(50), nullable=False)

    __table_args__ = (PrimaryKeyConstraint("id", "timestamp"),)
