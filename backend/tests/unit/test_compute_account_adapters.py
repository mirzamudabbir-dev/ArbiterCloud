"""Unit tests for compute-account adapters — read-only pod sync (§IND-7)."""
import asyncio
from datetime import UTC, datetime

import httpx
import pytest

from app.adapters.compute_accounts.base import ExternalPod
from app.adapters.compute_accounts.runpod import (
    _CIRCUIT_FAILURE_THRESHOLD,
    RunPodComputeAccountAdapter,
)


def _mock_transport(response_json: object, status_code: int = 200) -> httpx.MockTransport:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(status_code, json=response_json)

    return httpx.MockTransport(handler)


# ---------------------------------------------------------------------------
# validate_credential
# ---------------------------------------------------------------------------


def test_validate_credential_returns_account_id() -> None:
    client = httpx.AsyncClient(transport=_mock_transport({"data": {"myself": {"id": "user-123"}}}))
    adapter = RunPodComputeAccountAdapter(client=client)

    account_id = asyncio.run(adapter.validate_credential("good-key"))
    assert account_id == "user-123"


def test_validate_credential_returns_none_on_graphql_error() -> None:
    client = httpx.AsyncClient(transport=_mock_transport({"errors": [{"message": "unauthorized"}]}))
    adapter = RunPodComputeAccountAdapter(client=client)

    assert asyncio.run(adapter.validate_credential("bad-key")) is None


def test_validate_credential_returns_none_on_http_error() -> None:
    client = httpx.AsyncClient(transport=_mock_transport({"errors": ["boom"]}, status_code=500))
    adapter = RunPodComputeAccountAdapter(client=client)

    assert asyncio.run(adapter.validate_credential("any-key")) is None


def test_validate_credential_sends_bearer_header() -> None:
    captured: dict[str, str] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["authorization"] = request.headers.get("authorization", "")
        return httpx.Response(200, json={"data": {"myself": {"id": "user-123"}}})

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    adapter = RunPodComputeAccountAdapter(client=client)

    asyncio.run(adapter.validate_credential("my-secret-key"))
    assert captured["authorization"] == "Bearer my-secret-key"


# ---------------------------------------------------------------------------
# list_pods
# ---------------------------------------------------------------------------

_PODS_RESPONSE = {
    "data": {
        "myself": {
            "pods": [
                {
                    "id": "pod-1",
                    "name": "training-job",
                    "desiredStatus": "RUNNING",
                    "costPerHr": 0.69,
                    "runtime": {"uptimeInSeconds": 3600},
                    "machine": {
                        "gpuDisplayName": "NVIDIA GeForce RTX 4090",
                        "podHostId": "US-KS-2",
                    },
                },
                {
                    "id": "pod-2",
                    "name": "stopped-job",
                    "desiredStatus": "EXITED",
                    "costPerHr": 0.39,
                    "runtime": None,
                    "machine": {
                        "gpuDisplayName": "NVIDIA GeForce RTX 3090",
                        "podHostId": "EU-RO-1",
                    },
                },
            ]
        }
    }
}


def test_list_pods_parses_running_and_stopped_pods() -> None:
    client = httpx.AsyncClient(transport=_mock_transport(_PODS_RESPONSE))
    adapter = RunPodComputeAccountAdapter(client=client)

    pods = asyncio.run(adapter.list_pods("good-key"))

    assert len(pods) == 2
    running = next(p for p in pods if p.external_id == "pod-1")
    exited = next(p for p in pods if p.external_id == "pod-2")

    assert running.status == "running"
    assert running.gpu_type == "NVIDIA GeForce RTX 4090"
    assert running.datacenter_id == "US-KS-2"
    assert running.cost_per_hour == pytest.approx(0.69)
    assert running.started_at is not None
    assert running.started_at < datetime.now(UTC)

    assert exited.status == "exited"
    assert exited.started_at is None


def test_list_pods_returns_empty_on_http_error() -> None:
    client = httpx.AsyncClient(transport=_mock_transport({"errors": ["boom"]}, status_code=500))
    adapter = RunPodComputeAccountAdapter(client=client)

    assert asyncio.run(adapter.list_pods("good-key")) == []


def test_list_pods_returns_empty_when_no_pods_key() -> None:
    client = httpx.AsyncClient(transport=_mock_transport({"data": {"myself": {"pods": []}}}))
    adapter = RunPodComputeAccountAdapter(client=client)

    assert asyncio.run(adapter.list_pods("good-key")) == []


def test_list_pods_circuit_opens_after_repeated_failures() -> None:
    call_count = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal call_count
        call_count += 1
        return httpx.Response(500, json={"errors": ["boom"]})

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    adapter = RunPodComputeAccountAdapter(client=client)

    for _ in range(_CIRCUIT_FAILURE_THRESHOLD):
        assert asyncio.run(adapter.list_pods("good-key")) == []

    assert call_count == _CIRCUIT_FAILURE_THRESHOLD

    # Circuit is now open — further calls short-circuit without hitting the transport.
    assert asyncio.run(adapter.list_pods("good-key")) == []
    assert call_count == _CIRCUIT_FAILURE_THRESHOLD


def test_external_pod_is_frozen() -> None:
    pod = ExternalPod(
        external_id="pod-1",
        name="job",
        gpu_type="NVIDIA GeForce RTX 4090",
        datacenter_id="US-KS-2",
        cost_per_hour=0.69,
        status="running",
        started_at=None,
    )
    with pytest.raises(Exception):
        pod.status = "stopped"  # type: ignore[misc]
