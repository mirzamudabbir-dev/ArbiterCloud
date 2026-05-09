"""AMD GPU hardware adapter — MI300X, MI250, MI210 (§5.5)."""
import os
from typing import TypedDict

import structlog

from app.adapters.hardware.base import HardwareAdapter, HardwareUnit

log = structlog.get_logger()


class _GpuSpec(TypedDict):
    model: str
    flops_fp16: float
    tdp_watts: int
    flops_class: str
    price_per_hour: float


_AMD_CATALOG: dict[str, _GpuSpec] = {
    "mi300x": {
        "model": "AMD Instinct MI300X",
        "flops_fp16": 1307.0,
        "tdp_watts": 750,
        "flops_class": "ultra",
        "price_per_hour": 7.50,
    },
    "mi250": {
        "model": "AMD Instinct MI250",
        "flops_fp16": 362.0,
        "tdp_watts": 500,
        "flops_class": "high",
        "price_per_hour": 4.00,
    },
    "mi210": {
        "model": "AMD Instinct MI210",
        "flops_fp16": 181.0,
        "tdp_watts": 300,
        "flops_class": "mid",
        "price_per_hour": 2.50,
    },
}

_FLOPS_CLASS_MAP = {k: v["flops_class"] for k, v in _AMD_CATALOG.items()}


class AmdAdapter(HardwareAdapter):
    vendor = "amd"

    def __init__(self) -> None:
        self._api_key = os.getenv("AMD_API_KEY", "")
        self._base_url = os.getenv("AMD_CLOUD_BASE_URL", "")
        if not self._api_key or not self._base_url:
            log.warning(
                "amd_adapter_unconfigured",
                reason="AMD_API_KEY or AMD_CLOUD_BASE_URL not set",
            )

    async def get_available_units(self, region: str) -> list[HardwareUnit]:
        if not self._api_key or not self._base_url:
            return []
        units: list[HardwareUnit] = []
        for unit_id, spec in _AMD_CATALOG.items():
            units.append(
                HardwareUnit(
                    id=f"amd:{unit_id}:{region}",
                    vendor="amd",
                    model=spec["model"],
                    region=region,
                    available=True,
                    price_per_hour=spec["price_per_hour"],
                    flops_fp16=spec["flops_fp16"],
                    tdp_watts=spec["tdp_watts"],
                )
            )
        log.debug("amd_units_fetched", region=region, count=len(units))
        return units

    async def get_price_per_hour(self, unit_id: str, region: str) -> float:
        key = unit_id.split(":")[-2] if unit_id.count(":") >= 2 else unit_id
        spec = _AMD_CATALOG.get(key)
        return spec["price_per_hour"] if spec else 0.0

    def get_flops_class(self, unit_id: str) -> str:
        key = unit_id.split(":")[-2] if unit_id.count(":") >= 2 else unit_id
        return _FLOPS_CLASS_MAP.get(key, "unknown")
