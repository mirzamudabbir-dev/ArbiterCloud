"""Unit tests for pod_sync_worker — bridges RQ job into the async pod sync service (§IND-8)."""
import uuid
from contextlib import asynccontextmanager
from unittest.mock import AsyncMock, patch

from app.services.pod_sync_service import PodSyncResult
from app.workers.pod_sync_worker import _run, sync_pods_job

_TENANT_ID = uuid.uuid4()


@asynccontextmanager
async def _fake_session(tenant_id: uuid.UUID | None = None):  # type: ignore[no-untyped-def]
    yield AsyncMock()


async def test_run_calls_sync_tenant_pods() -> None:
    with (
        patch("app.workers.pod_sync_worker.get_session", _fake_session),
        patch("app.adapters.compute_accounts.runpod.RunPodComputeAccountAdapter") as adapter_cls,
        patch("app.services.pod_sync_service.sync_tenant_pods") as sync_mock,
    ):
        sync_mock.return_value = PodSyncResult(synced=2, skipped=0)

        await _run(_TENANT_ID)

        sync_mock.assert_called_once()
        adapter_cls.assert_called_once()


async def test_run_logs_and_swallows_exceptions() -> None:
    with (
        patch("app.workers.pod_sync_worker.get_session", _fake_session),
        patch("app.adapters.compute_accounts.runpod.RunPodComputeAccountAdapter"),
        patch("app.services.pod_sync_service.sync_tenant_pods") as sync_mock,
    ):
        sync_mock.side_effect = Exception("boom")

        # Must not raise.
        await _run(_TENANT_ID)


def test_sync_pods_job_bridges_to_run() -> None:
    with patch("app.workers.pod_sync_worker._run") as run_mock:
        run_mock.return_value = None
        with patch("app.workers.pod_sync_worker.asyncio.run") as asyncio_run_mock:
            sync_pods_job(str(_TENANT_ID))
            asyncio_run_mock.assert_called_once()
