import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.enums import ModeChangeTrigger, OperationalMode
from app.core.exceptions import AuthorizationError
from app.models.mode_change import ModeChange
from app.models.tenant import Tenant

_MODE_RANK: dict[str, int] = {
    OperationalMode.SHADOW: 0,
    OperationalMode.ADVISORY: 1,
    OperationalMode.GATED: 2,
    OperationalMode.AUTONOMOUS: 3,
}


async def get_current_mode(tenant_id: uuid.UUID, db: AsyncSession) -> OperationalMode:
    result = await db.execute(select(Tenant).where(Tenant.id == tenant_id))
    tenant = result.scalar_one()
    return OperationalMode(tenant.operational_mode)


async def promote(
    tenant_id: uuid.UUID,
    to_mode: OperationalMode,
    user_id: uuid.UUID,
    reason: str,
    db: AsyncSession,
) -> ModeChange:
    result = await db.execute(select(Tenant).where(Tenant.id == tenant_id))
    tenant = result.scalar_one()
    from_mode = OperationalMode(tenant.operational_mode)

    if _MODE_RANK[to_mode] <= _MODE_RANK[from_mode]:
        raise AuthorizationError(
            f"Cannot promote to {to_mode}: not higher than current mode {from_mode}"
        )

    tenant.operational_mode = to_mode
    change = ModeChange(
        tenant_id=tenant_id,
        from_mode=from_mode,
        to_mode=to_mode,
        triggered_by=ModeChangeTrigger.USER_ACTION,
        user_id=user_id,
        reason=reason,
    )
    db.add(change)
    return change


async def demote(
    tenant_id: uuid.UUID,
    to_mode: OperationalMode,
    reason: str,
    triggered_by: ModeChangeTrigger,
    db: AsyncSession,
    user_id: uuid.UUID | None = None,
) -> ModeChange:
    """One-step demotion — mirrors promote() but enforces downward rank movement."""
    result = await db.execute(select(Tenant).where(Tenant.id == tenant_id))
    tenant = result.scalar_one()
    from_mode = OperationalMode(tenant.operational_mode)

    if _MODE_RANK[to_mode] >= _MODE_RANK[from_mode]:
        raise AuthorizationError(
            f"Cannot demote to {to_mode}: not lower than current mode {from_mode}"
        )

    tenant.operational_mode = to_mode
    change = ModeChange(
        tenant_id=tenant_id,
        from_mode=from_mode,
        to_mode=to_mode,
        triggered_by=triggered_by,
        user_id=user_id,
        reason=reason,
    )
    db.add(change)
    return change
