"""RunPod account-link management — connect/revoke/sync (§IND-9)."""
import uuid

import structlog
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.adapters.compute_accounts.base import ComputeAccountAdapter
from app.config import Settings
from app.core.enums import ExternalLinkStatus, ExternalProvider
from app.core.exceptions import ExternalCredentialInvalidError, NotFoundError
from app.core.security import encrypt_credential
from app.models.audit import AuditLog
from app.models.external_account import ExternalAccountLink

log = structlog.get_logger()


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


async def get_runpod_link(
    tenant_id: uuid.UUID, db: AsyncSession
) -> ExternalAccountLink | None:
    result = await db.execute(
        select(ExternalAccountLink).where(
            ExternalAccountLink.tenant_id == tenant_id,
            ExternalAccountLink.provider == ExternalProvider.RUNPOD,
        )
    )
    return result.scalar_one_or_none()


async def connect_runpod(
    tenant_id: uuid.UUID,
    user_id: uuid.UUID | None,
    api_key: str,
    db: AsyncSession,
    adapter: ComputeAccountAdapter,
) -> ExternalAccountLink:
    """Validate the API key, store it encrypted, and trigger an immediate sync."""
    account_id = await adapter.validate_credential(api_key)
    if account_id is None:
        raise ExternalCredentialInvalidError("RunPod API key validation failed")

    settings = Settings()
    encrypted = encrypt_credential(api_key, settings)

    link = await get_runpod_link(tenant_id, db)
    if link is not None:
        link.encrypted_credential = encrypted
        link.external_account_id = account_id
        link.status = ExternalLinkStatus.CONNECTED
        link.last_sync_error = None
    else:
        link = ExternalAccountLink(
            tenant_id=tenant_id,
            provider=ExternalProvider.RUNPOD,
            external_account_id=account_id,
            encrypted_credential=encrypted,
            status=ExternalLinkStatus.CONNECTED,
        )
        db.add(link)
    await db.flush()

    db.add(
        AuditLog(
            tenant_id=tenant_id,
            user_id=user_id,
            action="integration.connected",
            resource_type="external_account_link",
            resource_id=link.id,
            payload={"provider": ExternalProvider.RUNPOD},
        )
    )

    _enqueue_pod_sync(tenant_id)

    log.info("account_link.connected", tenant_id=tenant_id, link_id=link.id)
    return link


async def revoke_runpod(
    tenant_id: uuid.UUID, user_id: uuid.UUID | None, db: AsyncSession
) -> None:
    """Revoke the tenant's RunPod link, deleting the stored credential."""
    link = await get_runpod_link(tenant_id, db)
    if link is None:
        raise NotFoundError("No RunPod account link found")

    link.status = ExternalLinkStatus.REVOKED
    link.encrypted_credential = ""

    db.add(
        AuditLog(
            tenant_id=tenant_id,
            user_id=user_id,
            action="integration.revoked",
            resource_type="external_account_link",
            resource_id=link.id,
            payload={"provider": ExternalProvider.RUNPOD},
        )
    )

    log.info("account_link.revoked", tenant_id=tenant_id, link_id=link.id)


async def trigger_sync(tenant_id: uuid.UUID, db: AsyncSession) -> None:
    """Enqueue an on-demand pod sync. Does not run inline."""
    link = await get_runpod_link(tenant_id, db)
    if link is None:
        raise NotFoundError("No RunPod account link found")

    _enqueue_pod_sync(tenant_id)
    log.info("account_link.sync_triggered", tenant_id=tenant_id, link_id=link.id)
