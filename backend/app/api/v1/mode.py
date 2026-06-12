import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, ConfigDict
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.enums import ModeChangeTrigger, OperationalMode
from app.core.exceptions import AuthorizationError
from app.deps import CurrentUser, get_current_tenant, get_db, require_admin
from app.models.mode_change import ModeChange
from app.models.tenant import Tenant
from app.models.user import User
from app.schemas.tenant import TenantRead
from app.services import mode_service
from app.services.email_service import send_mode_change_email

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


class ModeChangeRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    from_mode: str
    to_mode: str
    triggered_by: str
    user_id: uuid.UUID | None
    reason: str
    created_at: datetime


@router.get("/me", response_model=TenantRead)
async def get_current_tenant_info(tenant: Tenant = Depends(get_current_tenant)) -> TenantRead:
    return TenantRead.model_validate(tenant)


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
    if user.id is None:
        raise AuthorizationError("API key auth cannot perform mode changes")

    current_rank = _MODE_RANK[tenant.operational_mode]
    target_rank = _MODE_RANK[body.to_mode]

    if target_rank == current_rank:
        return ModeRead(
            operational_mode=OperationalMode(tenant.operational_mode),
            tenant_id=tenant.id,
        )

    previous_mode = tenant.operational_mode

    if target_rank > current_rank:
        await mode_service.promote(tenant.id, body.to_mode, user.id, body.reason, db)
    else:
        await mode_service.demote(
            tenant.id, body.to_mode, body.reason,
            ModeChangeTrigger.USER_ACTION, db, user_id=user.id,
        )

    user_result = await db.execute(select(User).where(User.id == user.id))
    actor = user_result.scalar_one_or_none()
    actor_email = actor.email if actor else "unknown"

    users_result = await db.execute(select(User).where(User.tenant_id == tenant.id))
    for u in users_result.scalars().all():
        send_mode_change_email(
            to_email=u.email,
            tenant_name=tenant.name,
            old_mode=previous_mode,
            new_mode=str(body.to_mode),
            changed_by_email=actor_email,
            is_self=True,
        )

    return ModeRead(operational_mode=body.to_mode, tenant_id=tenant.id)


@router.get("/me/mode-changes", response_model=list[ModeChangeRead])
async def list_mode_changes(
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    tenant: Tenant = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
) -> list[ModeChangeRead]:
    result = await db.execute(
        select(ModeChange)
        .where(ModeChange.tenant_id == tenant.id)
        .order_by(desc(ModeChange.created_at))
        .limit(limit)
        .offset(offset)
    )
    changes = result.scalars().all()
    return [ModeChangeRead.model_validate(c) for c in changes]
