"""Pod sync service — syncs a tenant's RunPod pods into Workload/WorkloadRun rows (§IND-8)."""
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime

import structlog
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.adapters.compute_accounts.base import ComputeAccountAdapter, ExternalPod
from app.adapters.hardware.runpod import region_code_for_datacenter
from app.config import Settings
from app.core.enums import (
    ExternalLinkStatus,
    ExternalProvider,
    TenantPlan,
    WorkloadClass,
    WorkloadStatus,
)
from app.core.security import decrypt_credential
from app.models.audit import AuditLog
from app.models.catalog import AIModel, Hardware
from app.models.external_account import ExternalAccountLink
from app.models.tenant import Tenant
from app.models.workload import Workload, WorkloadRun

log = structlog.get_logger()

UNIDENTIFIED_MODEL_NAME = "unidentified-workload"
_FREE_TIER_POD_CAP = 10

# RunPod gpuDisplayName -> seed/hardware.json `Hardware.model`, for the consumer/
# prosumer GPUs added in step 18 (§IND-4). Unmapped GPU types leave
# `submitted_config["hardware_id"]` unset; step 19's hardware-equivalence path
# then falls back to CONFIDENCE_NO_CURRENT_HARDWARE — known simplification,
# documented in the step-20 plan.
_GPU_DISPLAY_NAME_TO_HARDWARE_MODEL: dict[str, str] = {
    "NVIDIA GeForce RTX 4090": "RTX-4090-24GB",
    "NVIDIA GeForce RTX 3090": "RTX-3090-24GB",
    "NVIDIA A40": "A40-48GB",
    "NVIDIA RTX A6000": "A6000-48GB",
    "NVIDIA L40": "L40-48GB",
    "NVIDIA H100 PCIe": "H100-PCIe-80GB",
}


@dataclass(frozen=True)
class PodSyncResult:
    synced: int
    skipped: int


def _enqueue_optimizer(workload_id: uuid.UUID, tenant_id: uuid.UUID) -> None:
    """Fire-and-forget: enqueue optimizer job on Redis. Logs and continues on failure."""
    try:
        import redis
        from rq import Queue

        settings = Settings()
        conn = redis.Redis.from_url(settings.redis_url)
        q = Queue("optimizer", connection=conn)
        q.enqueue(
            "app.workers.optimizer_worker.optimize_workload_job",
            str(workload_id),
            str(tenant_id),
        )
        log.info("optimizer_job_enqueued", workload_id=workload_id, tenant_id=tenant_id)
    except Exception:
        log.warning("optimizer_enqueue_failed", workload_id=workload_id, tenant_id=tenant_id)


async def _resolve_hardware_id(db: AsyncSession, gpu_type: str) -> uuid.UUID | None:
    model_name = _GPU_DISPLAY_NAME_TO_HARDWARE_MODEL.get(gpu_type)
    if model_name is None:
        return None
    result = await db.execute(select(Hardware.id).where(Hardware.model == model_name))
    return result.scalar_one_or_none()


async def _upsert_workload(
    db: AsyncSession,
    tenant_id: uuid.UUID,
    pod: ExternalPod,
    sentinel_model_id: uuid.UUID,
) -> tuple[Workload, bool]:
    """Returns (workload, created)."""
    result = await db.execute(
        select(Workload).where(
            Workload.tenant_id == tenant_id, Workload.external_ref == pod.external_id
        )
    )
    workload = result.scalar_one_or_none()
    region = region_code_for_datacenter(pod.datacenter_id) or "unknown"

    if workload is not None:
        if workload.name != pod.name:
            workload.name = pod.name
        return workload, False

    hardware_id = await _resolve_hardware_id(db, pod.gpu_type)
    submitted_config: dict[str, object] = {
        "region": region,
        "estimated_duration_hours": 0.0,
    }
    if hardware_id is not None:
        submitted_config["hardware_id"] = str(hardware_id)

    workload = Workload(
        tenant_id=tenant_id,
        name=pod.name,
        workload_class=WorkloadClass.BACKGROUND_INFERENCE,
        model_id=sentinel_model_id,
        framework="pytorch",
        status=WorkloadStatus.READY,
        submitted_config=submitted_config,
        sla={},
        data_location=region,
        data_size_gb=0.0,
        allowed_regions=[region],
        external_ref=pod.external_id,
    )
    db.add(workload)
    await db.flush()
    return workload, True


def _record_run_if_due(
    db: AsyncSession,
    workload: Workload,
    pod: ExternalPod,
    link: ExternalAccountLink,
    region: str,
    now: datetime,
) -> None:
    """Append a WorkloadRun for elapsed time since the last sync (idempotent, §IND-8)."""
    if pod.status != "running":
        return

    run_start = pod.started_at
    if link.last_synced_at is not None and (run_start is None or link.last_synced_at > run_start):
        run_start = link.last_synced_at
    if run_start is None:
        return

    elapsed_hours = (now - run_start).total_seconds() / 3600.0
    if elapsed_hours <= 0:
        return

    db.add(
        WorkloadRun(
            workload_id=workload.id,
            started_at=run_start,
            finished_at=now,
            actual_cost_usd=pod.cost_per_hour * elapsed_hours,
            hardware_used=pod.gpu_type,
            region=region,
        )
    )


async def sync_tenant_pods(
    tenant_id: uuid.UUID, db: AsyncSession, adapter: ComputeAccountAdapter
) -> PodSyncResult:
    """Sync a tenant's external pods into Workload/WorkloadRun rows (§IND-8)."""
    link_result = await db.execute(
        select(ExternalAccountLink).where(
            ExternalAccountLink.tenant_id == tenant_id,
            ExternalAccountLink.provider == ExternalProvider.RUNPOD,
            ExternalAccountLink.status == ExternalLinkStatus.CONNECTED,
        )
    )
    link = link_result.scalar_one_or_none()
    if link is None:
        return PodSyncResult(synced=0, skipped=0)

    settings = Settings()
    credential = decrypt_credential(link.encrypted_credential, settings)

    try:
        pods = await adapter.list_pods(credential)
    except Exception as exc:
        link.status = ExternalLinkStatus.ERROR
        link.last_sync_error = str(exc)[:512]
        db.add(
            AuditLog(
                tenant_id=tenant_id,
                user_id=None,
                action="integration.sync_failed",
                resource_type="external_account_link",
                resource_id=link.id,
                payload={"provider": link.provider, "error": str(exc)[:200]},
            )
        )
        log.warning("pod_sync_failed", tenant_id=tenant_id, link_id=link.id)
        return PodSyncResult(synced=0, skipped=0)

    tenant_result = await db.execute(select(Tenant).where(Tenant.id == tenant_id))
    tenant = tenant_result.scalar_one()

    skipped = 0
    if tenant.plan == TenantPlan.FREE and len(pods) > _FREE_TIER_POD_CAP:
        max_dt = datetime.max.replace(tzinfo=UTC)
        pods_sorted = sorted(pods, key=lambda p: p.started_at or max_dt)
        skipped = len(pods_sorted) - _FREE_TIER_POD_CAP
        pods = pods_sorted[:_FREE_TIER_POD_CAP]

    sentinel_result = await db.execute(
        select(AIModel.id).where(AIModel.name == UNIDENTIFIED_MODEL_NAME)
    )
    sentinel_model_id = sentinel_result.scalar_one()

    now = datetime.now(UTC)
    synced = 0
    for pod in pods:
        workload, created = await _upsert_workload(db, tenant_id, pod, sentinel_model_id)
        region = region_code_for_datacenter(pod.datacenter_id) or "unknown"
        _record_run_if_due(db, workload, pod, link, region, now)
        if created:
            _enqueue_optimizer(workload.id, tenant_id)
        synced += 1

    link.last_synced_at = now
    link.last_sync_error = None
    link.status = ExternalLinkStatus.CONNECTED

    return PodSyncResult(synced=synced, skipped=skipped)
