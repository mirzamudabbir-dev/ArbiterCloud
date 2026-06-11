"""RunPod hardware adapter — live community-cloud GPU pricing/availability (§IND-4).

Unlike nvidia.py / amd.py / tpu.py (static catalogs), this adapter calls
RunPod's public GraphQL API for live pricing. No credential is required —
RunPod's gpuTypes/pricing query is public. Responses are cached in Redis
using the same 5-minute TTL convention as `app/services/carbon_service.py`.

Feasibility note: RunPod's GraphQL schema drifts over time. If `_GRAPHQL_URL`
or `_QUERY` stop matching the live schema, `get_available_units` logs
`runpod_adapter_fetch_failed` and returns an empty list — the registry's
fan-out (`HardwareRegistry.get_all_units`) tolerates per-adapter failures, so
this degrades gracefully rather than breaking the optimizer.
"""
import json
import time
from dataclasses import asdict
from typing import TypedDict

import httpx
import structlog

from app.adapters.hardware.base import HardwareAdapter, HardwareUnit

log = structlog.get_logger()

_GRAPHQL_URL = "https://api.runpod.io/graphql"
_TIMEOUT_SECONDS = 5.0
_CACHE_TTL_SECONDS = 300
_CIRCUIT_FAILURE_THRESHOLD = 3
_CIRCUIT_RESET_SECONDS = 60.0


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

_QUERY = """
query GpuTypes {
  gpuTypes {
    id
    displayName
    memoryInGb
    communityCloud
    lowestPrice(input: { gpuCount: 1 }) {
      uninterruptablePrice
    }
  }
}
"""


class _GpuSpec(TypedDict):
    slug: str
    flops_fp16: float
    tdp_watts: int
    flops_class: str


# RunPod's GraphQL doesn't expose FLOPS/TDP — these are our own specs for the
# consumer/prosumer GPUs added to seed/hardware.json (§IND-4), keyed by the
# `displayName` string RunPod's API returns. Verify this mapping against the
# live schema at deploy time; unmapped GPU types are skipped (see _parse_units).
_RUNPOD_GPU_SPECS: dict[str, _GpuSpec] = {
    "NVIDIA GeForce RTX 4090": {
        "slug": "rtx-4090-24gb",
        "flops_fp16": 165.0,
        "tdp_watts": 450,
        "flops_class": "mid",
    },
    "NVIDIA GeForce RTX 3090": {
        "slug": "rtx-3090-24gb",
        "flops_fp16": 71.0,
        "tdp_watts": 350,
        "flops_class": "mid",
    },
    "NVIDIA A40": {
        "slug": "a40-48gb",
        "flops_fp16": 149.7,
        "tdp_watts": 300,
        "flops_class": "mid",
    },
    "NVIDIA RTX A6000": {
        "slug": "a6000-48gb",
        "flops_fp16": 154.8,
        "tdp_watts": 300,
        "flops_class": "mid",
    },
    "NVIDIA L40": {
        "slug": "l40-48gb",
        "flops_fp16": 181.05,
        "tdp_watts": 300,
        "flops_class": "mid",
    },
    "NVIDIA H100 PCIe": {
        "slug": "h100-pcie-80gb",
        "flops_fp16": 800.0,
        "tdp_watts": 350,
        "flops_class": "ultra",
    },
}

# slug -> flops_class, derived from _RUNPOD_GPU_SPECS for get_flops_class (sync, no I/O).
_FLOPS_CLASS_BY_SLUG: dict[str, str] = {
    spec["slug"]: spec["flops_class"] for spec in _RUNPOD_GPU_SPECS.values()
}

# RunPod datacenter id -> Region.code (seed/regions.json), per §IND-5. Used by
# the hardware-equivalence path (step 19) and pod sync (step 20) to attach a
# carbon-aware Region to a RunPod datacenter. Step 20's
# app/adapters/compute_accounts/runpod.py should import this mapping from
# here rather than redefining it.
RUNPOD_DATACENTER_REGIONS: dict[str, str] = {
    "CA-MTL-1": "ca-montreal-1",
    "CA-MTL-2": "ca-montreal-1",
    "US-KS-2": "us-kansas-1",
    "US-KS-3": "us-kansas-1",
    "US-CA-2": "us-california-1",
    "US-TX-1": "us-texas-1",
    "US-TX-3": "us-texas-1",
    "US-TX-4": "us-texas-1",
    "US-IL-1": "us-illinois-1",
    "US-NC-1": "us-northcarolina-1",
    "US-GA-1": "us-georgia-1",
    "US-GA-2": "us-georgia-1",
    "EU-RO-1": "eu-romania-1",
    "EU-NL-1": "eu-netherlands-1",
    "EU-SE-1": "eu-sweden-1",
    "EU-CZ-1": "eu-czech-1",
    "OC-AU-1": "oc-australia-1",
    "AP-JP-1": "ap-japan-1",
}


def region_code_for_datacenter(datacenter_id: str) -> str | None:
    """Map a RunPod datacenter id to its `Region.code`, or None if unmapped."""
    return RUNPOD_DATACENTER_REGIONS.get(datacenter_id)


def _cache_key(region: str) -> str:
    return f"hardware:runpod:{region}"


def _serialize(units: list[HardwareUnit]) -> str:
    return json.dumps([asdict(u) for u in units])


def _deserialize(payload: str) -> list[HardwareUnit]:
    return [HardwareUnit(**raw) for raw in json.loads(payload)]


class RunPodHardwareAdapter(HardwareAdapter):
    vendor = "runpod"

    def __init__(
        self,
        client: httpx.AsyncClient | None = None,
        redis: object | None = None,
    ) -> None:
        self._client = client or httpx.AsyncClient(timeout=_TIMEOUT_SECONDS)
        self._redis = redis
        self._circuit = _CircuitBreaker(_CIRCUIT_FAILURE_THRESHOLD, _CIRCUIT_RESET_SECONDS)

    async def get_available_units(self, region: str) -> list[HardwareUnit]:
        if self._redis is not None:
            cached = await self._redis.get(_cache_key(region))  # type: ignore[attr-defined]
            if cached is not None:
                log.debug("runpod_cache_hit", region=region)
                return _deserialize(cached)

        if self._circuit.is_open():
            log.warning("runpod_adapter_circuit_open", region=region)
            return []

        try:
            response = await self._client.post(
                _GRAPHQL_URL, json={"query": _QUERY}, timeout=_TIMEOUT_SECONDS
            )
            response.raise_for_status()
            data = response.json()
        except (httpx.HTTPError, ValueError) as exc:
            self._circuit.record_failure()
            log.error("runpod_adapter_fetch_failed", region=region, error=str(exc))
            return []

        self._circuit.record_success()
        units = self._parse_units(data, region)

        if self._redis is not None:
            await self._redis.setex(  # type: ignore[attr-defined]
                _cache_key(region), _CACHE_TTL_SECONDS, _serialize(units)
            )

        log.debug("runpod_units_fetched", region=region, count=len(units))
        return units

    def _parse_units(self, data: object, region: str) -> list[HardwareUnit]:
        units: list[HardwareUnit] = []
        if not isinstance(data, dict):
            return units

        gpu_types = data.get("data", {}).get("gpuTypes", [])
        for gpu in gpu_types:
            display_name = gpu.get("displayName", "")
            spec = _RUNPOD_GPU_SPECS.get(display_name)
            if spec is None:
                log.debug("runpod_gpu_unmapped", display_name=display_name)
                continue
            if not gpu.get("communityCloud"):
                continue

            price_info = gpu.get("lowestPrice") or {}
            price = price_info.get("uninterruptablePrice")
            if price is None:
                continue

            units.append(
                HardwareUnit(
                    id=f"runpod:{spec['slug']}:{region}",
                    vendor="runpod",
                    model=gpu["displayName"],
                    region=region,
                    available=True,
                    price_per_hour=float(price),
                    flops_fp16=spec["flops_fp16"],
                    tdp_watts=spec["tdp_watts"],
                )
            )

        return units

    async def get_price_per_hour(self, unit_id: str, region: str) -> float:
        units = await self.get_available_units(region)
        for unit in units:
            if unit.id == unit_id:
                return unit.price_per_hour
        return 0.0

    def get_flops_class(self, unit_id: str) -> str:
        slug = unit_id.split(":")[-2] if unit_id.count(":") >= 2 else unit_id
        return _FLOPS_CLASS_BY_SLUG.get(slug, "unknown")
