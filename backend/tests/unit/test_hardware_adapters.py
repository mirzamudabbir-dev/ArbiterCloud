"""Unit tests for hardware adapter layer (Feature 1 — Cross-Hardware Abstraction)."""
import asyncio

import pytest

from app.adapters.hardware.amd import AmdAdapter
from app.adapters.hardware.base import HardwareAdapter, HardwareUnit
from app.adapters.hardware.nvidia import NvidiaAdapter
from app.adapters.hardware.registry import HardwareRegistry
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
