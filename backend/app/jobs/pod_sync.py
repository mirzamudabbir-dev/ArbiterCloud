"""Periodic pod-sync scheduling — enqueues pod_sync jobs for due tenants (§IND-8)."""
import uuid
from datetime import UTC, datetime, timedelta

import structlog
from sqlalchemy import select

from app.config import Settings
from app.core.enums import ExternalLinkStatus, ExternalProvider, TenantPlan
from app.db.session import get_session
from app.models.external_account import ExternalAccountLink
from app.models.tenant import Tenant

log = structlog.get_logger()

_FREE_TIER_INTERVAL = timedelta(minutes=30)
_PAID_TIER_INTERVAL = timedelta(minutes=5)


def _enqueue_pod_sync(tenant_id: uuid.UUID) -> None:
    """Fire-and-forget: enqueue pod sync job on Redis. Logs and continues on failure."""
    try:
        import redis
        from rq import Queue

        settings = Settings()
        conn = redis.Redis.from_url(settings.redis_url)
        q = Queue("pod_sync", connection=conn)
        q.enqueue("app.workers.pod_sync_worker.sync_pods_job", str(tenant_id))
        log.info("pod_sync_job_enqueued", tenant_id=tenant_id)
    except Exception:
        log.warning("pod_sync_enqueue_failed", tenant_id=tenant_id)


def _interval_for_plan(plan: str) -> timedelta:
    if plan == TenantPlan.FREE:
        return _FREE_TIER_INTERVAL
    return _PAID_TIER_INTERVAL


async def enqueue_due_pod_syncs() -> None:
    """Runs periodically. Enqueues a pod_sync job for each connected RunPod link
    whose plan-driven sync interval has elapsed since its last sync."""
    now = datetime.now(UTC)
    async with get_session(tenant_id=None) as db:
        result = await db.execute(
            select(ExternalAccountLink, Tenant.plan)
            .join(Tenant, Tenant.id == ExternalAccountLink.tenant_id)
            .where(
                ExternalAccountLink.provider == ExternalProvider.RUNPOD,
                ExternalAccountLink.status == ExternalLinkStatus.CONNECTED,
            )
        )
        for link, plan in result.all():
            if link.last_synced_at is None or now - link.last_synced_at >= _interval_for_plan(plan):
                _enqueue_pod_sync(link.tenant_id)
