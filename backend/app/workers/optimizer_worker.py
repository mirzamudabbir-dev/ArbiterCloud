"""RQ worker entry point for the optimizer job (§5.5 queue requirement)."""
import asyncio
import uuid

import structlog
from redis.asyncio import Redis

from app.config import Settings
from app.db.session import get_session

log = structlog.get_logger()


def optimize_workload_job(workload_id_str: str, tenant_id_str: str) -> None:
    """RQ job function — bridges sync RQ context into the async optimizer."""
    asyncio.run(_run(uuid.UUID(workload_id_str), uuid.UUID(tenant_id_str)))


def optimize_group_job(group_id_str: str, tenant_id_str: str) -> None:
    """RQ job function for MILP group optimization — bridges sync RQ into async."""
    asyncio.run(_run_group(uuid.UUID(group_id_str), uuid.UUID(tenant_id_str)))


async def _run(workload_id: uuid.UUID, tenant_id: uuid.UUID) -> None:
    log.info("optimizer_worker_start", workload_id=workload_id, tenant_id=tenant_id)
    try:
        async with get_session(tenant_id=tenant_id) as db:
            from sqlalchemy import select

            from app.adapters.hardware.amd import AmdAdapter
            from app.adapters.hardware.edge import EdgeHardwareAdapter
            from app.adapters.hardware.nvidia import NvidiaAdapter
            from app.adapters.hardware.registry import HardwareRegistry
            from app.adapters.hardware.runpod import RunPodHardwareAdapter
            from app.adapters.hardware.tpu import TpuAdapter
            from app.models.tenant import Tenant
            from app.models.workload import Workload
            from app.services.optimizer.engine import run_optimization

            wl_result = await db.execute(select(Workload).where(Workload.id == workload_id))
            workload = wl_result.scalar_one_or_none()
            if workload is None:
                log.warning("optimizer_worker_workload_not_found", workload_id=workload_id)
                return

            tenant_result = await db.execute(select(Tenant).where(Tenant.id == tenant_id))
            tenant = tenant_result.scalar_one_or_none()
            if tenant is None:
                log.warning("optimizer_worker_tenant_not_found", tenant_id=tenant_id)
                return

            redis: Redis[str] = Redis.from_url(Settings().redis_url, decode_responses=True)
            try:
                registry = HardwareRegistry()
                registry.register(NvidiaAdapter())
                registry.register(AmdAdapter())
                registry.register(TpuAdapter())
                registry.register(RunPodHardwareAdapter(redis=redis))
                registry.register(EdgeHardwareAdapter(db))

                await run_optimization(workload, tenant, db, registry=registry)
            finally:
                await redis.close()
    except Exception:
        log.exception("optimizer_worker_error", workload_id=workload_id, tenant_id=tenant_id)


async def _run_group(group_id: uuid.UUID, tenant_id: uuid.UUID) -> None:
    log.info("group_optimizer_worker_start", group_id=group_id, tenant_id=tenant_id)
    try:
        async with get_session(tenant_id=tenant_id) as db:
            from app.services.workload_group_service import run_group_optimization

            await run_group_optimization(group_id, tenant_id, db)
    except Exception:
        log.exception("group_optimizer_worker_error", group_id=group_id, tenant_id=tenant_id)
