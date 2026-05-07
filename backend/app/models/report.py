import uuid
from datetime import datetime

from sqlalchemy import DateTime, String, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TenantScopedMixin, TimestampMixin


class ReportExport(Base, TenantScopedMixin, TimestampMixin):
    __tablename__ = "report_exports"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="pending")
    format: Mapped[str] = mapped_column(String(10), nullable=False, default="csv")
    period_from: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    period_to: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    s3_key: Mapped[str | None] = mapped_column(String(512), nullable=True)
    download_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    requested_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), nullable=True
    )
