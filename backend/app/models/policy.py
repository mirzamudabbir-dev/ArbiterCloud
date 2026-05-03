import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, String
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.enums import OperationalMode, PolicyResult
from app.models.base import Base, TenantScopedMixin, TimestampMixin


class Policy(Base, TenantScopedMixin, TimestampMixin):
    __tablename__ = "policies"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    rules: Mapped[dict[str, object]] = mapped_column(JSONB, nullable=False)
    enforcement_mode: Mapped[str] = mapped_column(
        String(20), nullable=False, default=OperationalMode.SHADOW
    )
    # null = applies to all workload classes
    workload_class_scope: Mapped[list[str] | None] = mapped_column(
        ARRAY(String()), nullable=True
    )


class PolicyEvaluation(Base, TenantScopedMixin, TimestampMixin):
    __tablename__ = "policy_evaluations"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    workload_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("workloads.id"), nullable=False, index=True
    )
    policy_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("policies.id"), nullable=False, index=True
    )
    result: Mapped[str] = mapped_column(String(20), nullable=False)
    details: Mapped[dict[str, object]] = mapped_column(JSONB, nullable=False)
    evaluated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
