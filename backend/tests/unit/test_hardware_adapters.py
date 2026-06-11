"""Unit tests for hardware adapter layer (Feature 1 — Cross-Hardware Abstraction)."""
import asyncio
import json
from pathlib import Path

import httpx
import pytest

from app.adapters.hardware.amd import AmdAdapter
from app.adapters.hardware.base import HardwareAdapter, HardwareUnit
from app.adapters.hardware.nvidia import NvidiaAdapter
from app.adapters.hardware.registry import HardwareRegistry
from app.adapters.hardware.runpod import (
    _CIRCUIT_FAILURE_THRESHOLD,
    RUNPOD_DATACENTER_REGIONS,
    RunPodHardwareAdapter,
    region_code_for_datacenter,
)
from app.adapters.hardware.tpu import TpuAdapter

# ---------------------------------------------------------------------------
# HardwareUnit
# ---------------------------------------------------------------------------


def test_hardware_unit_is_frozen() -> None:
    unit = HardwareUnit(
        id="nvidia:a100-80gb:us-east-1",
        vendor="nvidia",
        model="NVIDIA A100 80GB",
        region="us-east-1",
        available=True,
        price_per_hour=3.20,
        flops_fp16=312.0,
        tdp_watts=400,
    )
    with pytest.raises(Exception):
        unit.available = False  # type: ignore[misc]


def test_hardware_unit_hashable() -> None:
    unit = HardwareUnit(
        id="amd:mi300x:eu-west-1",
        vendor="amd",
        model="AMD MI300X",
        region="eu-west-1",
        available=True,
        price_per_hour=7.50,
        flops_fp16=1307.0,
        tdp_watts=750,
    )
    s: set[HardwareUnit] = {unit}
    assert unit in s


# ---------------------------------------------------------------------------
# NvidiaAdapter
# ---------------------------------------------------------------------------


def test_nvidia_adapter_returns_empty_without_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("NVIDIA_API_KEY", raising=False)
    monkeypatch.delenv("NVIDIA_CLOUD_BASE_URL", raising=False)
    adapter = NvidiaAdapter()
    result = asyncio.run(adapter.get_available_units("us-east-1"))
    assert result == []


def test_nvidia_adapter_returns_units_when_configured(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("NVIDIA_API_KEY", "test-key")
    monkeypatch.setenv("NVIDIA_CLOUD_BASE_URL", "https://api.nvidia.test")
    adapter = NvidiaAdapter()
    result = asyncio.run(adapter.get_available_units("us-east-1"))
    assert len(result) > 0
    for unit in result:
        assert unit.vendor == "nvidia"
        assert unit.region == "us-east-1"
        assert unit.available is True
        assert unit.price_per_hour > 0
        assert unit.tdp_watts > 0
        assert unit.flops_fp16 > 0


def test_nvidia_flops_class(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("NVIDIA_API_KEY", "k")
    monkeypatch.setenv("NVIDIA_CLOUD_BASE_URL", "u")
    adapter = NvidiaAdapter()
    assert adapter.get_flops_class("nvidia:h100-sxm:us-east-1") == "ultra"
    assert adapter.get_flops_class("nvidia:a100-80gb:us-east-1") == "high"
    assert adapter.get_flops_class("nvidia:unknown-chip:us-east-1") == "unknown"


# ---------------------------------------------------------------------------
# AmdAdapter
# ---------------------------------------------------------------------------


def test_amd_adapter_returns_empty_without_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("AMD_API_KEY", raising=False)
    monkeypatch.delenv("AMD_CLOUD_BASE_URL", raising=False)
    adapter = AmdAdapter()
    result = asyncio.run(adapter.get_available_units("eu-west-1"))
    assert result == []


def test_amd_adapter_returns_units_when_configured(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AMD_API_KEY", "test-key")
    monkeypatch.setenv("AMD_CLOUD_BASE_URL", "https://api.amd.test")
    adapter = AmdAdapter()
    result = asyncio.run(adapter.get_available_units("eu-west-1"))
    assert len(result) > 0
    for unit in result:
        assert unit.vendor == "amd"
        assert unit.region == "eu-west-1"


def test_amd_flops_class(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AMD_API_KEY", "k")
    monkeypatch.setenv("AMD_CLOUD_BASE_URL", "u")
    adapter = AmdAdapter()
    assert adapter.get_flops_class("amd:mi300x:us-east-1") == "ultra"
    assert adapter.get_flops_class("amd:mi210:us-east-1") == "mid"


# ---------------------------------------------------------------------------
# TpuAdapter
# ---------------------------------------------------------------------------


def test_tpu_adapter_returns_empty_without_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("GOOGLE_CLOUD_PROJECT", raising=False)
    monkeypatch.delenv("GOOGLE_APPLICATION_CREDENTIALS", raising=False)
    adapter = TpuAdapter()
    result = asyncio.run(adapter.get_available_units("us-central1"))
    assert result == []


def test_tpu_adapter_returns_pod_slices_as_units(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GOOGLE_CLOUD_PROJECT", "my-project")
    monkeypatch.setenv("GOOGLE_APPLICATION_CREDENTIALS", "/path/creds.json")
    adapter = TpuAdapter()
    result = asyncio.run(adapter.get_available_units("us-central1"))
    assert len(result) > 0
    for unit in result:
        assert unit.vendor == "tpu"
        assert unit.region == "us-central1"
        # each unit ID encodes chip count — confirms slices are individual units
        assert "chip" in unit.id


def test_tpu_flops_class(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GOOGLE_CLOUD_PROJECT", "p")
    monkeypatch.setenv("GOOGLE_APPLICATION_CREDENTIALS", "/c")
    adapter = TpuAdapter()
    assert adapter.get_flops_class("tpu:v5p-8chip:us-central1") == "ultra"
    assert adapter.get_flops_class("tpu:v4-8chip:us-central1") == "high"


# ---------------------------------------------------------------------------
# HardwareRegistry
# ---------------------------------------------------------------------------


def test_registry_fans_out_and_flattens(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("NVIDIA_API_KEY", "k")
    monkeypatch.setenv("NVIDIA_CLOUD_BASE_URL", "u")
    monkeypatch.setenv("AMD_API_KEY", "k")
    monkeypatch.setenv("AMD_CLOUD_BASE_URL", "u")
    monkeypatch.delenv("GOOGLE_CLOUD_PROJECT", raising=False)
    monkeypatch.delenv("GOOGLE_APPLICATION_CREDENTIALS", raising=False)

    registry = HardwareRegistry()
    registry.register(NvidiaAdapter())
    registry.register(AmdAdapter())
    registry.register(TpuAdapter())  # will return [] — unconfigured

    units = asyncio.run(registry.get_all_units("us-east-1"))
    vendors = {u.vendor for u in units}
    assert "nvidia" in vendors
    assert "amd" in vendors
    assert "tpu" not in vendors  # TPU unconfigured → empty


def test_registry_skips_failing_adapter() -> None:
    class BrokenAdapter(HardwareAdapter):
        vendor = "broken"

        async def get_available_units(self, region: str) -> list[HardwareUnit]:
            raise RuntimeError("boom")

        async def get_price_per_hour(self, unit_id: str, region: str) -> float:
            return 0.0

        def get_flops_class(self, unit_id: str) -> str:
            return "unknown"

    class GoodAdapter(HardwareAdapter):
        vendor = "good"

        async def get_available_units(self, region: str) -> list[HardwareUnit]:
            return [
                HardwareUnit(
                    id="good:unit1:us-east-1",
                    vendor="good",
                    model="Good GPU",
                    region=region,
                    available=True,
                    price_per_hour=1.0,
                    flops_fp16=100.0,
                    tdp_watts=200,
                )
            ]

        async def get_price_per_hour(self, unit_id: str, region: str) -> float:
            return 1.0

        def get_flops_class(self, unit_id: str) -> str:
            return "mid"

    registry = HardwareRegistry()
    registry.register(BrokenAdapter())
    registry.register(GoodAdapter())

    units = asyncio.run(registry.get_all_units("us-east-1"))
    assert len(units) == 1
    assert units[0].vendor == "good"


def test_empty_registry_returns_empty_list() -> None:
    registry = HardwareRegistry()
    result = asyncio.run(registry.get_all_units("us-east-1"))
    assert result == []


# ---------------------------------------------------------------------------
# RunPodHardwareAdapter
# ---------------------------------------------------------------------------


class _InMemoryRedis:
    """Minimal in-memory Redis stand-in — mirrors tests/integration/test_carbon_endpoints.py."""

    def __init__(self) -> None:
        self._store: dict[str, str] = {}

    async def get(self, key: str) -> str | None:
        return self._store.get(key)

    async def setex(self, key: str, ttl: int, value: str) -> None:
        self._store[key] = value


_GPU_TYPES_RESPONSE = {
    "data": {
        "gpuTypes": [
            {
                "id": "NVIDIA GeForce RTX 4090",
                "displayName": "NVIDIA GeForce RTX 4090",
                "memoryInGb": 24,
                "communityCloud": True,
                "lowestPrice": {"uninterruptablePrice": 0.69},
            },
            {
                "id": "NVIDIA H100 PCIe",
                "displayName": "NVIDIA H100 PCIe",
                "memoryInGb": 80,
                "communityCloud": True,
                "lowestPrice": {"uninterruptablePrice": 2.49},
            },
            # community cloud unavailable — should be skipped
            {
                "id": "NVIDIA A100 80GB SXM",
                "displayName": "NVIDIA A100 80GB SXM",
                "memoryInGb": 80,
                "communityCloud": False,
                "lowestPrice": {"uninterruptablePrice": 1.89},
            },
            # no price — should be skipped
            {
                "id": "NVIDIA RTX 3090",
                "displayName": "NVIDIA GeForce RTX 3090",
                "memoryInGb": 24,
                "communityCloud": True,
                "lowestPrice": {"uninterruptablePrice": None},
            },
            # not in our spec map — should be skipped
            {
                "id": "AMD MI300X",
                "displayName": "AMD Instinct MI300X",
                "memoryInGb": 192,
                "communityCloud": True,
                "lowestPrice": {"uninterruptablePrice": 4.50},
            },
        ]
    }
}


def _mock_transport(response_json: object, status_code: int = 200) -> httpx.MockTransport:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(status_code, json=response_json)

    return httpx.MockTransport(handler)


def test_runpod_adapter_parses_known_gpus_and_skips_others() -> None:
    client = httpx.AsyncClient(transport=_mock_transport(_GPU_TYPES_RESPONSE))
    adapter = RunPodHardwareAdapter(client=client)

    units = asyncio.run(adapter.get_available_units("US-KS-2"))

    models = {u.model for u in units}
    assert "NVIDIA GeForce RTX 4090" in models
    assert "NVIDIA H100 PCIe" in models
    assert "NVIDIA A100 80GB SXM" not in models  # not communityCloud
    assert "NVIDIA GeForce RTX 3090" not in models  # no price
    assert "AMD Instinct MI300X" not in models  # not in spec map

    for unit in units:
        assert unit.vendor == "runpod"
        assert unit.region == "US-KS-2"
        assert unit.available is True
        assert unit.price_per_hour > 0
        assert unit.id.startswith("runpod:")


def test_runpod_adapter_returns_empty_on_http_error() -> None:
    client = httpx.AsyncClient(transport=_mock_transport({"errors": ["boom"]}, status_code=500))
    adapter = RunPodHardwareAdapter(client=client)

    units = asyncio.run(adapter.get_available_units("US-KS-2"))

    assert units == []


def test_runpod_adapter_caches_in_redis() -> None:
    call_count = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal call_count
        call_count += 1
        return httpx.Response(200, json=_GPU_TYPES_RESPONSE)

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    redis = _InMemoryRedis()
    adapter = RunPodHardwareAdapter(client=client, redis=redis)

    first = asyncio.run(adapter.get_available_units("US-KS-2"))
    second = asyncio.run(adapter.get_available_units("US-KS-2"))

    assert call_count == 1
    assert [u.id for u in first] == [u.id for u in second]
    assert json.loads(asyncio.run(redis.get("hardware:runpod:US-KS-2")) or "[]")


def test_runpod_flops_class() -> None:
    adapter = RunPodHardwareAdapter(client=httpx.AsyncClient())
    assert adapter.get_flops_class("runpod:h100-pcie-80gb:US-KS-2") == "ultra"
    assert adapter.get_flops_class("runpod:rtx-4090-24gb:US-KS-2") == "mid"
    assert adapter.get_flops_class("runpod:unknown-gpu:US-KS-2") == "unknown"


def test_runpod_get_price_per_hour() -> None:
    client = httpx.AsyncClient(transport=_mock_transport(_GPU_TYPES_RESPONSE))
    adapter = RunPodHardwareAdapter(client=client)

    price = asyncio.run(adapter.get_price_per_hour("runpod:rtx-4090-24gb:US-KS-2", "US-KS-2"))
    assert price == 0.69

    missing = asyncio.run(adapter.get_price_per_hour("runpod:nonexistent:US-KS-2", "US-KS-2"))
    assert missing == 0.0


def test_runpod_adapter_circuit_opens_after_repeated_failures() -> None:
    call_count = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal call_count
        call_count += 1
        return httpx.Response(500, json={"errors": ["boom"]})

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    adapter = RunPodHardwareAdapter(client=client)

    for _ in range(_CIRCUIT_FAILURE_THRESHOLD):
        assert asyncio.run(adapter.get_available_units("US-KS-2")) == []

    assert call_count == _CIRCUIT_FAILURE_THRESHOLD

    # Circuit is now open — further calls short-circuit without hitting the transport.
    assert asyncio.run(adapter.get_available_units("US-KS-2")) == []
    assert call_count == _CIRCUIT_FAILURE_THRESHOLD


def test_runpod_adapter_circuit_recovers_after_success() -> None:
    adapter = RunPodHardwareAdapter(client=httpx.AsyncClient())

    for _ in range(_CIRCUIT_FAILURE_THRESHOLD):
        adapter._circuit.record_failure()
    assert adapter._circuit.is_open()

    adapter._circuit.record_success()
    assert not adapter._circuit.is_open()


def test_runpod_registered_in_registry() -> None:
    registry = HardwareRegistry()
    client = httpx.AsyncClient(transport=_mock_transport(_GPU_TYPES_RESPONSE))
    registry.register(RunPodHardwareAdapter(client=client))

    units = asyncio.run(registry.get_all_units("US-KS-2"))
    assert any(u.vendor == "runpod" for u in units)


# ---------------------------------------------------------------------------
# RunPod datacenter -> Region mapping (§IND-5, step 18)
# ---------------------------------------------------------------------------


def test_region_code_for_datacenter_known_and_unknown() -> None:
    assert region_code_for_datacenter("CA-MTL-1") == "ca-montreal-1"
    assert region_code_for_datacenter("CA-MTL-2") == "ca-montreal-1"
    assert region_code_for_datacenter("XX-UNKNOWN") is None


def test_runpod_datacenter_regions_match_seeded_regions() -> None:
    seed_path = Path(__file__).parent.parent.parent / "seed" / "regions.json"
    with open(seed_path) as f:
        regions = json.load(f)

    seeded_codes = {region["code"] for region in regions}

    for datacenter_id, region_code in RUNPOD_DATACENTER_REGIONS.items():
        assert region_code in seeded_codes, (
            f"{datacenter_id} maps to {region_code!r}, which is missing from seed/regions.json"
        )
