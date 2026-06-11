import uuid

from sqlalchemy import Float, String
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.enums import AccountType, OperationalMode, TenantPlan
from app.models.base import Base, TimestampMixin


class Tenant(Base, TimestampMixin):
    __tablename__ = "tenants"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    plan: Mapped[str] = mapped_column(
        String(20), nullable=False, default=TenantPlan.FREE
    )
    account_type: Mapped[str] = mapped_column(
        String(20), nullable=False, default=AccountType.ORGANIZATION
    )
    operational_mode: Mapped[str] = mapped_column(
        String(20), nullable=False, default=OperationalMode.SHADOW
    )
    confidence_threshold: Mapped[float] = mapped_column(
        Float, nullable=False, default=0.5
    )
    settings: Mapped[dict[str, object]] = mapped_column(
        JSONB, nullable=False, default=dict
    )
