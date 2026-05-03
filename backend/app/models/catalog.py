import uuid
from datetime import datetime

from sqlalchemy import DateTime, Float, Integer, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.enums import Architecture, EfficiencySource, Precision
from app.models.base import Base, TimestampMixin


class AIModel(Base, TimestampMixin):
    """ORM class named AIModel; table is 'models' per DESIGN.md."""

    __tablename__ = "models"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False, unique=True)
    family: Mapped[str] = mapped_column(String(100), nullable=False)
    architecture: Mapped[str] = mapped_column(String(50), nullable=False)
    parameter_count: Mapped[int] = mapped_column(Integer, nullable=False)
    framework: Mapped[str] = mapped_column(String(100), nullable=False)
    default_precision: Mapped[str] = mapped_column(String(10), nullable=False)


class Hardware(Base, TimestampMixin):
    __tablename__ = "hardware"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    vendor: Mapped[str] = mapped_column(String(100), nullable=False)
    model: Mapped[str] = mapped_column(String(100), nullable=False)
    tdp_watts: Mapped[int] = mapped_column(Integer, nullable=False)
    flops_fp16: Mapped[float] = mapped_column(Float, nullable=False)
    flops_int8: Mapped[float] = mapped_column(Float, nullable=False)
    memory_gb: Mapped[int] = mapped_column(Integer, nullable=False)
    memory_bandwidth_gbps: Mapped[float] = mapped_column(Float, nullable=False)
    flops_class: Mapped[str] = mapped_column(String(50), nullable=False)


class EfficiencyProfile(Base, TimestampMixin):
    __tablename__ = "efficiency_profiles"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    model_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), nullable=False, index=True
    )
    hardware_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), nullable=False, index=True
    )
    precision: Mapped[str] = mapped_column(String(10), nullable=False)
    throughput_per_sec: Mapped[float] = mapped_column(Float, nullable=False)
    avg_utilization: Mapped[float] = mapped_column(Float, nullable=False)
    flops_per_watt: Mapped[float] = mapped_column(Float, nullable=False)
    confidence_floor: Mapped[float] = mapped_column(Float, nullable=False)
    source: Mapped[str] = mapped_column(String(30), nullable=False)
    source_url: Mapped[str | None] = mapped_column(String(512), nullable=True)
    measured_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    last_validated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
