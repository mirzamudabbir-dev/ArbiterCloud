"""Policy CRUD and dry-run endpoints (§7)."""
import uuid

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from app.deps import CurrentUser, get_current_tenant, get_current_user, get_db, require_admin
from app.models.tenant import Tenant
from app.schemas.policy import PolicyCreate, PolicyRead, PolicyUpdate
from app.services.policy.engine import (
    create_policy,
    delete_policy,
    dry_run_policy,
    get_policy,
    list_policies,
    update_policy,
)

router = APIRouter(prefix="/policies", tags=["policies"])


@router.get("", response_model=list[PolicyRead])
async def list_policies_endpoint(
    _user: CurrentUser = Depends(get_current_user),
    tenant: Tenant = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
) -> list[PolicyRead]:
    policies = await list_policies(tenant.id, db)
    return [PolicyRead.model_validate(p) for p in policies]


@router.post("", response_model=PolicyRead, status_code=201)
async def create_policy_endpoint(
    body: PolicyCreate,
    _admin: CurrentUser = Depends(require_admin),
    tenant: Tenant = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
) -> PolicyRead:
    try:
        policy = await create_policy(body, tenant, db)
    except ValidationError as exc:
        raise HTTPException(status_code=422, detail=exc.errors()) from exc
    return PolicyRead.model_validate(policy)


@router.put("/{policy_id}", response_model=PolicyRead)
async def update_policy_endpoint(
    policy_id: uuid.UUID,
    body: PolicyUpdate,
    _admin: CurrentUser = Depends(require_admin),
    tenant: Tenant = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
) -> PolicyRead:
    try:
        policy = await update_policy(policy_id, body, tenant.id, db)
    except ValidationError as exc:
        raise HTTPException(status_code=422, detail=exc.errors()) from exc
    return PolicyRead.model_validate(policy)


@router.delete("/{policy_id}", status_code=204)
async def delete_policy_endpoint(
    policy_id: uuid.UUID,
    _admin: CurrentUser = Depends(require_admin),
    tenant: Tenant = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
) -> Response:
    await delete_policy(policy_id, tenant.id, db)
    return Response(status_code=204)


@router.post("/{policy_id}/dry-run", response_model=dict)
async def dry_run_endpoint(
    policy_id: uuid.UUID,
    _user: CurrentUser = Depends(get_current_user),
    tenant: Tenant = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
) -> dict[str, object]:
    policy = await get_policy(policy_id, tenant.id, db)
    return await dry_run_policy(policy, db)
