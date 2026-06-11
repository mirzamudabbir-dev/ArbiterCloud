"""RunPod compute-account adapter — read-only pod sync (§IND-7, step 20).

Calls RunPod's authenticated GraphQL API (`myself { ... }`) using the
tenant's own API key. **Read-only**: only ever calls query operations, never
mutations — we never start, stop, or modify a tenant's pods.

Mirrors the circuit-breaker / timeout / injectable-client conventions of
`app/adapters/hardware/runpod.py`, and reuses its
`RUNPOD_DATACENTER_REGIONS` / `region_code_for_datacenter` mapping rather
than redefining it.
"""
import time
from datetime import UTC, datetime, timedelta
from typing import Literal

import httpx
import structlog

from app.adapters.compute_accounts.base import ComputeAccountAdapter, ExternalPod

log = structlog.get_logger()

_GRAPHQL_URL = "https://api.runpod.io/graphql"
_TIMEOUT_SECONDS = 5.0
_CIRCUIT_FAILURE_THRESHOLD = 3
_CIRCUIT_RESET_SECONDS = 60.0

_VALIDATE_QUERY = """
query Myself {
  myself {
    id
  }
}
"""

_LIST_PODS_QUERY = """
query MyPods {
  myself {
    pods {
      id
      name
      desiredStatus
      costPerHr
      runtime {
        uptimeInSeconds
      }
      machine {
        gpuDisplayName
        podHostId
      }
    }
  }
}
"""


class _CircuitBreaker:
    """Opens after consecutive failures; stays open for a cooldown window."""

    def __init__(self, failure_threshold: int, reset_seconds: float) -> None:
        self._failure_threshold = failure_threshold
        self._reset_seconds = reset_seconds
        self._consecutive_failures = 0
        self._opened_at: float | None = None

    def is_open(self) -> bool:
        if self._opened_at is None:
            return False
        if time.monotonic() - self._opened_at >= self._reset_seconds:
            return False
        return True

    def record_success(self) -> None:
        self._consecutive_failures = 0
        self._opened_at = None

    def record_failure(self) -> None:
        self._consecutive_failures += 1
        if self._consecutive_failures >= self._failure_threshold:
            self._opened_at = time.monotonic()


def _status_from_desired(desired_status: str | None) -> Literal["running", "stopped", "exited"]:
    if desired_status == "RUNNING":
        return "running"
    if desired_status == "EXITED":
        return "exited"
    return "stopped"


class RunPodComputeAccountAdapter(ComputeAccountAdapter):
    provider = "runpod"

    def __init__(self, client: httpx.AsyncClient | None = None) -> None:
        self._client = client or httpx.AsyncClient(timeout=_TIMEOUT_SECONDS)
        self._circuit = _CircuitBreaker(_CIRCUIT_FAILURE_THRESHOLD, _CIRCUIT_RESET_SECONDS)

    async def _post(self, credential: str, query: str) -> dict[str, object] | None:
        if self._circuit.is_open():
            log.warning("runpod_compute_adapter_circuit_open")
            return None

        try:
            response = await self._client.post(
                _GRAPHQL_URL,
                json={"query": query},
                headers={"Authorization": f"Bearer {credential}"},
                timeout=_TIMEOUT_SECONDS,
            )
            response.raise_for_status()
            data = response.json()
        except (httpx.HTTPError, ValueError) as exc:
            self._circuit.record_failure()
            log.error("runpod_compute_adapter_fetch_failed", error=str(exc))
            return None

        if "errors" in data:
            self._circuit.record_failure()
            log.error("runpod_compute_adapter_graphql_error", errors=data["errors"])
            return None

        self._circuit.record_success()
        return data.get("data") if isinstance(data, dict) else None

    async def validate_credential(self, credential: str) -> str | None:
        data = await self._post(credential, _VALIDATE_QUERY)
        if data is None:
            return None
        myself = data.get("myself")
        if not isinstance(myself, dict):
            return None
        account_id = myself.get("id")
        return str(account_id) if account_id else None

    async def list_pods(self, credential: str) -> list[ExternalPod]:
        data = await self._post(credential, _LIST_PODS_QUERY)
        if data is None:
            return []

        myself = data.get("myself")
        if not isinstance(myself, dict):
            return []

        pods: list[ExternalPod] = []
        for pod in myself.get("pods") or []:
            machine = pod.get("machine") or {}
            runtime = pod.get("runtime") or {}
            status = _status_from_desired(pod.get("desiredStatus"))

            started_at: datetime | None = None
            uptime_seconds = runtime.get("uptimeInSeconds")
            if status == "running" and uptime_seconds is not None:
                started_at = datetime.now(UTC) - timedelta(seconds=float(uptime_seconds))

            pods.append(
                ExternalPod(
                    external_id=str(pod["id"]),
                    name=str(pod.get("name", "")),
                    gpu_type=str(machine.get("gpuDisplayName", "")),
                    datacenter_id=str(machine.get("podHostId", "")),
                    cost_per_hour=float(pod.get("costPerHr") or 0.0),
                    status=status,
                    started_at=started_at,
                )
            )

        return pods
