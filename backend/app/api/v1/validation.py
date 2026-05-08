"""Validation endpoints — variance summary, by-class, by-model (§7, Principle #4)."""
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.deps import CurrentUser, get_current_tenant, get_current_user, get_db
from app.models.tenant import Tenant
from app.schemas.validation import (
    ValidationByClass,
    ValidationByModel,
    ValidationSummary,
    VarianceHistogramBucket,
)
from app.services.validation_service import get_by_class, get_by_model, get_histogram, get_summary

router = APIRouter(prefix="/validation", tags=["validation"])


@router.get("/summary", response_model=ValidationSummary)
async def get_summary_endpoint(
    _user: CurrentUser = Depends(get_current_user),
    tenant: Tenant = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
) -> ValidationSummary:
    return await get_summary(tenant.id, db)


@router.get("/by-class", response_model=list[ValidationByClass])
async def get_by_class_endpoint(
    _user: CurrentUser = Depends(get_current_user),
    tenant: Tenant = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
) -> list[ValidationByClass]:
    return await get_by_class(tenant.id, db)


@router.get("/by-model", response_model=list[ValidationByModel])
async def get_by_model_endpoint(
    _user: CurrentUser = Depends(get_current_user),
    tenant: Tenant = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
) -> list[ValidationByModel]:
    return await get_by_model(tenant.id, db)


@router.get("/histogram", response_model=list[VarianceHistogramBucket])
async def get_histogram_endpoint(
    _user: CurrentUser = Depends(get_current_user),
    tenant: Tenant = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
) -> list[VarianceHistogramBucket]:
    return await get_histogram(tenant.id, db)
