"""Reporting endpoints — summary, shadow savings, export jobs (§7, METHODOLOGY.md)."""
import uuid
from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.deps import CurrentUser, get_current_tenant, get_current_user, get_db
from app.models.tenant import Tenant
from app.schemas.reporting import (
    ReportExportCreate,
    ReportExportRead,
    ReportSummary,
    ShadowSavingsReport,
)
from app.services.reporting_service import (
    create_export_job,
    get_export,
    get_shadow_savings,
    get_summary,
)

router = APIRouter(prefix="/reports", tags=["reports"])


@router.get("/summary", response_model=ReportSummary)
async def get_summary_endpoint(
    from_dt: datetime | None = None,
    to_dt: datetime | None = None,
    _user: CurrentUser = Depends(get_current_user),
    tenant: Tenant = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
) -> ReportSummary:
    now = datetime.now(UTC)
    effective_to = to_dt or now
    effective_from = from_dt or (effective_to - timedelta(days=30))
    return await get_summary(tenant.id, effective_from, effective_to, db)


@router.get("/shadow-savings", response_model=ShadowSavingsReport)
async def get_shadow_savings_endpoint(
    _user: CurrentUser = Depends(get_current_user),
    tenant: Tenant = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
) -> ShadowSavingsReport:
    return await get_shadow_savings(tenant.id, db)


@router.post("/export", response_model=ReportExportRead, status_code=status.HTTP_202_ACCEPTED)
async def create_export_endpoint(
    body: ReportExportCreate,
    user: CurrentUser = Depends(get_current_user),
    tenant: Tenant = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
) -> ReportExportRead:
    export = await create_export_job(tenant.id, body, user.id, db)
    return ReportExportRead.model_validate(export)


@router.get("/exports/{export_id}", response_model=ReportExportRead)
async def get_export_endpoint(
    export_id: uuid.UUID,
    _user: CurrentUser = Depends(get_current_user),
    tenant: Tenant = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
) -> ReportExportRead:
    export = await get_export(tenant.id, export_id, db)
    return ReportExportRead.model_validate(export)
