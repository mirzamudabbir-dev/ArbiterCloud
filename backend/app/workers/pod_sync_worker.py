"""RQ worker entry point for pod sync jobs (§IND-8)."""
import asyncio
import uuid

import structlog

from app.db.session import get_session

log = structlog.get_logger()


def sync_pods_job(tenant_id_str: str) -> None:
    """RQ job function — bridges sync RQ context into the async pod sync service."""
    asyncio.run(_run(uuid.UUID(tenant_id_str)))


async def _run(tenant_id: uuid.UUID) -> None:
    log.info("pod_sync_worker_start", tenant_id=tenant_id)
    try:
        async with get_session(tenant_id=tenant_id) as db:
            from app.adapters.compute_accounts.runpod import RunPodComputeAccountAdapter
            from app.services.pod_sync_service import sync_tenant_pods

            adapter = RunPodComputeAccountAdapter()
            result = await sync_tenant_pods(tenant_id, db, adapter)
            log.info(
                "pod_sync_worker_done",
                tenant_id=tenant_id,
                synced=result.synced,
                skipped=result.skipped,
            )
    except Exception:
        log.exception("pod_sync_worker_error", tenant_id=tenant_id)
