import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.enums import OperationalMode
from app.core.exceptions import AuthorizationError
from app.deps import CurrentUser, get_current_tenant, get_db, require_admin
from app.models.tenant import Tenant
from app.services import mode_service

_MODE_RANK: dict[str, int] = {
    OperationalMode.SHADOW: 0,
    OperationalMode.ADVISORY: 1,
    OperationalMode.GATED: 2,
    OperationalMode.AUTONOMOUS: 3,
}

router = APIRouter(prefix="/tenants", tags=["tenants"])


class ModeRead(BaseModel):
    operational_mode: OperationalMode
    tenant_id: uuid.UUID


class ModeChangeRequest(BaseModel):
    to_mode: OperationalMode
    reason: str


@router.get("/me/mode", response_model=ModeRead)
async def get_mode(tenant: Tenant = Depends(get_current_tenant)) -> ModeRead:
    return ModeRead(
        operational_mode=OperationalMode(tenant.operational_mode),
        tenant_id=tenant.id,
    )


@router.post("/me/mode", response_model=ModeRead)
async def change_mode(
    body: ModeChangeRequest,
    tenant: Tenant = Depends(get_current_tenant),
    user: CurrentUser = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
) -> ModeRead:
    current_rank = _MODE_RANK[tenant.operational_mode]
    target_rank = _MODE_RANK[body.to_mode]

    if target_rank == current_rank:
        return ModeRead(
            operational_mode=OperationalMode(tenant.operational_mode),
            tenant_id=tenant.id,
        )

    if target_rank < current_rank:
        raise HTTPException(
            status_code=status.HTTP_501_NOT_IMPLEMENTED,
            detail="Mode demotion is not yet implemented (Step 9)",
        )

    if user.id is None:
        raise AuthorizationError("API key auth cannot perform mode changes")

    await mode_service.promote(tenant.id, body.to_mode, user.id, body.reason, db)

    return ModeRead(operational_mode=body.to_mode, tenant_id=tenant.id)
