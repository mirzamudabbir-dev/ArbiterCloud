import uuid
from datetime import UTC, datetime

import structlog
from fastapi import APIRouter, Depends, Query, status
from pydantic import BaseModel
from redis.asyncio import Redis
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings
from app.core.enums import OperationalMode, TenantPlan, UserRole
from app.core.exceptions import AuthorizationError, NotFoundError
from app.deps import CurrentUser, get_redis, get_unscoped_db, require_admin
from app.models.audit import AuditLog
from app.models.invite import Invite
from app.models.tenant import Tenant
from app.models.user import User
from app.schemas.invite import InviteCreate, InviteListResponse, InviteRead, InviteReadWithStatus
from app.schemas.tenant import TenantRead
from app.schemas.user import UserRead
from app.schemas.waitlist import (
    WaitlistEntryRead,
    WaitlistInviteResponse,
    WaitlistListResponse,
    WaitlistUpdate,
)
from app.services import invite_service, waitlist_service
from app.services.email_service import send_plan_change_email

log = structlog.get_logger()
router = APIRouter(prefix="/admin", tags=["admin"])
_settings = Settings()

_MODE_RANK: dict[str, int] = {
    OperationalMode.SHADOW: 0,
    OperationalMode.ADVISORY: 1,
    OperationalMode.GATED: 2,
    OperationalMode.AUTONOMOUS: 3,
}


def _invite_with_status(invite: Invite) -> InviteReadWithStatus:
    now = datetime.now(UTC)
    expires = invite.expires_at
    if expires.tzinfo is None:
        expires = expires.replace(tzinfo=UTC)
    if invite.revoked_at is not None:
        status_val = "revoked"
    elif invite.used_by is not None:
        status_val = "used"
    elif expires < now:
        status_val = "expired"
    else:
        status_val = "pending"
    base = InviteRead.model_validate(invite)
    return InviteReadWithStatus(**base.model_dump(), status=status_val)


# ---------------------------------------------------------------------------
# Invites
# ---------------------------------------------------------------------------


class InviteCreateResponse(InviteReadWithStatus):
    invite_url: str


@router.post("/invites", status_code=status.HTTP_201_CREATED, response_model=InviteCreateResponse)
async def create_invite(
    body: InviteCreate,
    admin: CurrentUser = Depends(require_admin),
    db: AsyncSession = Depends(get_unscoped_db),
    redis: Redis = Depends(get_redis),  # type: ignore[type-arg]
) -> InviteCreateResponse:
    if admin.id is None:
        raise AuthorizationError("API key auth cannot generate invites")
    invite = await invite_service.create_invite(
        admin_user_id=admin.id,
        db=db,
        redis=redis,
        email=body.email,
        tenant_id=None,  # platform-level invite; no tenant scope
    )
    db.add(AuditLog(
        tenant_id=admin.tenant_id,
        user_id=admin.id,
        action="invite.created",
        resource_type="invite",
        resource_id=invite.id,
        payload={"email": body.email},
        created_at=datetime.now(UTC),
    ))
    await db.flush()
    base = _invite_with_status(invite)
    invite_url = f"{_settings.app_base_url}/register?invite={invite.token}"
    return InviteCreateResponse(**base.model_dump(), invite_url=invite_url)


@router.get("/invites", response_model=InviteListResponse)
async def list_invites(
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=50, ge=1, le=200),
    status_filter: str | None = Query(default=None, alias="status"),
    admin: CurrentUser = Depends(require_admin),
    db: AsyncSession = Depends(get_unscoped_db),
) -> InviteListResponse:
    invites, total = await invite_service.list_invites(
        db, page=page, limit=limit, status_filter=status_filter
    )
    return InviteListResponse(
        items=[_invite_with_status(i) for i in invites],
        total=total,
        page=page,
        limit=limit,
    )


@router.delete("/invites/{token}", status_code=status.HTTP_204_NO_CONTENT)
async def revoke_invite(
    token: str,
    admin: CurrentUser = Depends(require_admin),
    db: AsyncSession = Depends(get_unscoped_db),
    redis: Redis = Depends(get_redis),  # type: ignore[type-arg]
) -> None:
    if admin.id is None:
        raise AuthorizationError("API key auth cannot revoke invites")
    invite = await invite_service.revoke_invite(token, db, redis)
    if invite is None:
        raise NotFoundError("Invite token not found")
    db.add(AuditLog(
        tenant_id=admin.tenant_id,
        user_id=admin.id,
        action="invite.revoked",
        resource_type="invite",
        resource_id=invite.id,
        payload={"token_prefix": token[:8]},
        created_at=datetime.now(UTC),
    ))


# ---------------------------------------------------------------------------
# Users
# ---------------------------------------------------------------------------


class AdminUserUpdateBody(BaseModel):
    role: UserRole | None = None
    is_active: bool | None = None


@router.get("/users", response_model=list[UserRead])
async def list_users(
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=50, ge=1, le=200),
    admin: CurrentUser = Depends(require_admin),
    db: AsyncSession = Depends(get_unscoped_db),
) -> list[UserRead]:
    offset = (page - 1) * limit
    result = await db.execute(
        select(User).order_by(User.created_at.desc()).offset(offset).limit(limit)
    )
    users = result.scalars().all()
    return [UserRead.model_validate(u) for u in users]


@router.patch("/users/{user_id}", response_model=UserRead)
async def update_user(
    user_id: uuid.UUID,
    body: AdminUserUpdateBody,
    admin: CurrentUser = Depends(require_admin),
    db: AsyncSession = Depends(get_unscoped_db),
) -> UserRead:
    if admin.id is None:
        raise AuthorizationError("API key auth cannot update users")
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if user is None:
        raise NotFoundError(f"User {user_id} not found")

    changes: dict[str, object] = {}
    if body.role is not None:
        changes["role"] = str(body.role)
        user.role = str(body.role)
    if body.is_active is not None:
        changes["is_active"] = body.is_active
        user.is_active = body.is_active

    await db.flush()
    await db.refresh(user)
    db.add(AuditLog(
        tenant_id=admin.tenant_id,
        user_id=admin.id,
        action="user.updated",
        resource_type="user",
        resource_id=user_id,
        payload=changes,
        created_at=datetime.now(UTC),
    ))
    return UserRead.model_validate(user)


# ---------------------------------------------------------------------------
# Tenants
# ---------------------------------------------------------------------------


class TenantAdminRead(TenantRead):
    user_count: int = 0


class TenantModeUpdate(BaseModel):
    mode: OperationalMode
    reason: str


class TenantPlanUpdate(BaseModel):
    plan: TenantPlan


@router.get("/tenants", response_model=list[TenantAdminRead])
async def list_tenants(
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=50, ge=1, le=200),
    admin: CurrentUser = Depends(require_admin),
    db: AsyncSession = Depends(get_unscoped_db),
) -> list[TenantAdminRead]:
    offset = (page - 1) * limit
    result = await db.execute(
        select(Tenant).order_by(Tenant.created_at.desc()).offset(offset).limit(limit)
    )
    tenants = result.scalars().all()
    out: list[TenantAdminRead] = []
    for t in tenants:
        count_result = await db.execute(
            select(func.count()).select_from(User).where(User.tenant_id == t.id)
        )
        user_count = count_result.scalar_one()
        base = TenantRead.model_validate(t)
        out.append(TenantAdminRead(**base.model_dump(), user_count=user_count))
    return out


@router.patch("/tenants/{tenant_id}/mode", response_model=TenantRead)
async def update_tenant_mode(
    tenant_id: uuid.UUID,
    body: TenantModeUpdate,
    admin: CurrentUser = Depends(require_admin),
    db: AsyncSession = Depends(get_unscoped_db),
) -> TenantRead:
    if admin.id is None:
        raise AuthorizationError("API key auth cannot change tenant mode")
    result = await db.execute(select(Tenant).where(Tenant.id == tenant_id))
    tenant = result.scalar_one_or_none()
    if tenant is None:
        raise NotFoundError(f"Tenant {tenant_id} not found")

    previous_mode = tenant.operational_mode
    action = (
        "mode.promoted"
        if _MODE_RANK[str(body.mode)] > _MODE_RANK[previous_mode]
        else "mode.demoted"
    )
    tenant.operational_mode = str(body.mode)
    await db.flush()

    db.add(AuditLog(
        tenant_id=tenant_id,
        user_id=admin.id,
        action=action,
        resource_type="tenant",
        resource_id=tenant_id,
        payload={
            "previous_mode": previous_mode,
            "new_mode": str(body.mode),
            "reason": body.reason,
            "triggered_by": "user_action",
        },
        created_at=datetime.now(UTC),
    ))
    log.info("tenant.mode_changed", tenant_id=tenant_id, from_mode=previous_mode, to_mode=body.mode)
    return TenantRead.model_validate(tenant)


@router.patch("/tenants/{tenant_id}/plan", response_model=TenantRead)
async def update_tenant_plan(
    tenant_id: uuid.UUID,
    body: TenantPlanUpdate,
    admin: CurrentUser = Depends(require_admin),
    db: AsyncSession = Depends(get_unscoped_db),
) -> TenantRead:
    if admin.id is None:
        raise AuthorizationError("API key auth cannot change tenant plan")
    result = await db.execute(select(Tenant).where(Tenant.id == tenant_id))
    tenant = result.scalar_one_or_none()
    if tenant is None:
        raise NotFoundError(f"Tenant {tenant_id} not found")

    previous_plan = tenant.plan
    if previous_plan == str(body.plan):
        return TenantRead.model_validate(tenant)

    tenant.plan = str(body.plan)
    await db.flush()

    db.add(AuditLog(
        tenant_id=tenant_id,
        user_id=admin.id,
        action="plan.changed",
        resource_type="tenant",
        resource_id=tenant_id,
        payload={
            "previous_plan": previous_plan,
            "new_plan": str(body.plan),
            "triggered_by": "admin_action",
        },
        created_at=datetime.now(UTC),
    ))

    admin_result = await db.execute(select(User).where(User.id == admin.id))
    admin_user = admin_result.scalar_one_or_none()
    admin_email = admin_user.email if admin_user else "admin"

    users_result = await db.execute(select(User).where(User.tenant_id == tenant_id))
    tenant_users = users_result.scalars().all()
    for user in tenant_users:
        send_plan_change_email(
            to_email=user.email,
            tenant_name=tenant.name,
            old_plan=previous_plan,
            new_plan=str(body.plan),
            changed_by_email=admin_email,
            is_self=False,
        )

    log.info("tenant.plan_changed", tenant_id=tenant_id, from_plan=previous_plan, to_plan=body.plan)
    return TenantRead.model_validate(tenant)


# ---------------------------------------------------------------------------
# System health
# ---------------------------------------------------------------------------


class ServiceHealth(BaseModel):
    name: str
    status: str
    metric_label: str
    metric_value: str
    last_checked_at: datetime


class SystemHealthResponse(BaseModel):
    services: list[ServiceHealth]
    any_degraded: bool


@router.get("/system", response_model=SystemHealthResponse)
async def system_health(
    admin: CurrentUser = Depends(require_admin),
    db: AsyncSession = Depends(get_unscoped_db),
    redis: Redis = Depends(get_redis),  # type: ignore[type-arg]
) -> SystemHealthResponse:
    now = datetime.now(UTC)
    services: list[ServiceHealth] = []

    # DB health
    try:
        t0 = datetime.now(UTC)
        await db.execute(select(func.now()))
        elapsed_ms = int((datetime.now(UTC) - t0).total_seconds() * 1000)
        services.append(ServiceHealth(
            name="Database",
            status="healthy",
            metric_label="response time",
            metric_value=f"{elapsed_ms}ms",
            last_checked_at=now,
        ))
    except Exception:
        services.append(ServiceHealth(
            name="Database",
            status="down",
            metric_label="response time",
            metric_value="—",
            last_checked_at=now,
        ))

    # Redis health
    try:
        info = await redis.info("memory")
        used_mb = int(info.get("used_memory", 0)) // (1024 * 1024)
        services.append(ServiceHealth(
            name="Redis",
            status="healthy",
            metric_label="memory used",
            metric_value=f"{used_mb}MB",
            last_checked_at=now,
        ))
    except Exception:
        services.append(ServiceHealth(
            name="Redis",
            status="down",
            metric_label="memory used",
            metric_value="—",
            last_checked_at=now,
        ))

    # Carbon feed
    try:
        from app.models.carbon import CarbonIntensitySample
        result = await db.execute(
            select(CarbonIntensitySample.timestamp)
            .order_by(CarbonIntensitySample.timestamp.desc())
            .limit(1)
        )
        latest = result.scalar_one_or_none()
        if latest is not None:
            if latest.tzinfo is None:
                latest = latest.replace(tzinfo=UTC)
            age_min = int((now - latest).total_seconds() / 60)
            feed_status = "healthy" if age_min < 120 else "degraded"
            services.append(ServiceHealth(
                name="Carbon Feed",
                status=feed_status,
                metric_label="last updated",
                metric_value=f"{age_min}m ago",
                last_checked_at=now,
            ))
        else:
            services.append(ServiceHealth(
                name="Carbon Feed",
                status="degraded",
                metric_label="last updated",
                metric_value="no data",
                last_checked_at=now,
            ))
    except Exception:
        services.append(ServiceHealth(
            name="Carbon Feed",
            status="down",
            metric_label="last updated",
            metric_value="—",
            last_checked_at=now,
        ))

    # Queue depth
    try:
        queue_len = await redis.llen("rq:queue:default")
        queue_status = "healthy" if queue_len < 100 else "degraded"
        services.append(ServiceHealth(
            name="Queue",
            status=queue_status,
            metric_label="depth",
            metric_value=str(queue_len),
            last_checked_at=now,
        ))
    except Exception:
        services.append(ServiceHealth(
            name="Queue",
            status="down",
            metric_label="depth",
            metric_value="—",
            last_checked_at=now,
        ))

    any_degraded = any(s.status != "healthy" for s in services)
    return SystemHealthResponse(services=services, any_degraded=any_degraded)


# ---------------------------------------------------------------------------
# Audit log
# ---------------------------------------------------------------------------


class AuditLogRead(BaseModel):
    model_config = {"from_attributes": True}

    id: uuid.UUID
    tenant_id: uuid.UUID
    user_id: uuid.UUID | None
    action: str
    resource_type: str
    resource_id: uuid.UUID
    payload: dict[str, object]
    created_at: datetime


class AuditLogListResponse(BaseModel):
    items: list[AuditLogRead]
    total: int
    page: int
    limit: int


@router.get("/audit", response_model=AuditLogListResponse)
async def list_audit_logs(
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=50, ge=1, le=200),
    tenant_id: uuid.UUID | None = Query(default=None),
    action: str | None = Query(default=None),
    date_from: datetime | None = Query(default=None),
    date_to: datetime | None = Query(default=None),
    admin: CurrentUser = Depends(require_admin),
    db: AsyncSession = Depends(get_unscoped_db),
) -> AuditLogListResponse:
    q = select(AuditLog).order_by(AuditLog.created_at.desc())
    count_q = select(func.count()).select_from(AuditLog)

    if tenant_id is not None:
        q = q.where(AuditLog.tenant_id == tenant_id)
        count_q = count_q.where(AuditLog.tenant_id == tenant_id)
    if action is not None:
        q = q.where(AuditLog.action.ilike(f"%{action}%"))
        count_q = count_q.where(AuditLog.action.ilike(f"%{action}%"))
    if date_from is not None:
        q = q.where(AuditLog.created_at >= date_from)
        count_q = count_q.where(AuditLog.created_at >= date_from)
    if date_to is not None:
        q = q.where(AuditLog.created_at <= date_to)
        count_q = count_q.where(AuditLog.created_at <= date_to)

    total_result = await db.execute(count_q)
    total = total_result.scalar_one()

    offset = (page - 1) * limit
    result = await db.execute(q.offset(offset).limit(limit))
    logs = result.scalars().all()
    return AuditLogListResponse(
        items=[AuditLogRead.model_validate(entry) for entry in logs],
        total=total,
        page=page,
        limit=limit,
    )


# ---------------------------------------------------------------------------
# Waitlist
# ---------------------------------------------------------------------------


@router.get("/waitlist", response_model=WaitlistListResponse)
async def list_waitlist(
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=50, ge=1, le=200),
    status_filter: str | None = Query(default=None, alias="status"),
    admin: CurrentUser = Depends(require_admin),
    db: AsyncSession = Depends(get_unscoped_db),
) -> WaitlistListResponse:
    entries, total = await waitlist_service.list_waitlist(
        db, status_filter=status_filter, page=page, limit=limit
    )
    return WaitlistListResponse(
        items=[WaitlistEntryRead.model_validate(e) for e in entries],
        total=total,
        page=page,
        limit=limit,
    )


@router.patch("/waitlist/{entry_id}", response_model=WaitlistEntryRead)
async def update_waitlist_entry(
    entry_id: uuid.UUID,
    body: WaitlistUpdate,
    admin: CurrentUser = Depends(require_admin),
    db: AsyncSession = Depends(get_unscoped_db),
) -> WaitlistEntryRead:
    if admin.id is None:
        raise AuthorizationError("API key auth cannot update waitlist entries")
    entry = await waitlist_service.update_status(
        entry_id=entry_id,
        status=body.status,
        notes=body.notes,
        db=db,
    )
    if entry is None:
        raise NotFoundError(f"Waitlist entry {entry_id} not found")
    db.add(AuditLog(
        tenant_id=admin.tenant_id,
        user_id=admin.id,
        action="waitlist.updated",
        resource_type="waitlist_entry",
        resource_id=entry_id,
        payload={"status": body.status, "has_notes": body.notes is not None},
        created_at=datetime.now(UTC),
    ))
    return WaitlistEntryRead.model_validate(entry)


@router.post("/waitlist/{entry_id}/invite", response_model=WaitlistInviteResponse)
async def invite_from_waitlist(
    entry_id: uuid.UUID,
    admin: CurrentUser = Depends(require_admin),
    db: AsyncSession = Depends(get_unscoped_db),
    redis: Redis = Depends(get_redis),  # type: ignore[type-arg]
) -> WaitlistInviteResponse:
    if admin.id is None:
        raise AuthorizationError("API key auth cannot generate invites")
    result = await waitlist_service.convert_to_invite(
        entry_id=entry_id,
        admin_user_id=admin.id,
        db=db,
        redis=redis,
    )
    if result is None:
        raise NotFoundError(f"Waitlist entry {entry_id} not found")
    entry, token = result
    invite_url = f"{_settings.app_base_url}/register?invite={token}"
    db.add(AuditLog(
        tenant_id=admin.tenant_id,
        user_id=admin.id,
        action="waitlist.invited",
        resource_type="waitlist_entry",
        resource_id=entry_id,
        payload={"email": entry.email},
        created_at=datetime.now(UTC),
    ))

    from app.services.email_service import send_invite_email
    send_invite_email(entry.email, invite_url)

    return WaitlistInviteResponse(
        invite_url=invite_url,
        waitlist_entry=WaitlistEntryRead.model_validate(entry),
    )


@router.delete("/waitlist/{entry_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_waitlist_entry(
    entry_id: uuid.UUID,
    admin: CurrentUser = Depends(require_admin),
    db: AsyncSession = Depends(get_unscoped_db),
) -> None:
    if admin.id is None:
        raise AuthorizationError("API key auth cannot delete waitlist entries")
    deleted = await waitlist_service.delete_entry(entry_id, db)
    if not deleted:
        raise NotFoundError(f"Waitlist entry {entry_id} not found")
    db.add(AuditLog(
        tenant_id=admin.tenant_id,
        user_id=admin.id,
        action="waitlist.deleted",
        resource_type="waitlist_entry",
        resource_id=entry_id,
        payload={},
        created_at=datetime.now(UTC),
    ))
