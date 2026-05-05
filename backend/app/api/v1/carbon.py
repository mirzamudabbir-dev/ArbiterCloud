from datetime import UTC, datetime

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.deps import CurrentUser, get_carbon_service, get_current_user, get_db
from app.models.carbon import Region
from app.schemas.carbon import CarbonIntensityResponse, RegionRead
from app.services.carbon_service import CarbonService

router = APIRouter(prefix="/carbon", tags=["carbon"])


@router.get("/intensity", response_model=CarbonIntensityResponse)
async def get_intensity(
    region: str,
    at: datetime | None = None,
    _user: CurrentUser = Depends(get_current_user),
    svc: CarbonService = Depends(get_carbon_service),
) -> CarbonIntensityResponse:
    ts = at if at is not None else datetime.now(UTC)
    reading = await svc.get_intensity(region, ts)
    return CarbonIntensityResponse(
        region=reading.region,
        at=reading.at,
        gco2_per_kwh=reading.gco2_per_kwh,
        source=reading.source,
        type=reading.type,
    )


@router.get("/regions", response_model=list[RegionRead])
async def list_regions(
    _user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[Region]:
    result = await db.execute(select(Region).order_by(Region.code))
    return list(result.scalars().all())
