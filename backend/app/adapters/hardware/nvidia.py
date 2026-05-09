"""NVIDIA GPU hardware adapter — A100, H100, H200 (§5.5)."""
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


_NVIDIA_CATALOG: dict[str, _GpuSpec] = {
    "a100-80gb": {
        "model": "NVIDIA A100 80GB",
        "flops_fp16": 312.0,
        "tdp_watts": 400,
        "flops_class": "high",
        "price_per_hour": 3.20,
    },
    "a100-40gb": {
        "model": "NVIDIA A100 40GB",
        "flops_fp16": 312.0,
        "tdp_watts": 300,
        "flops_class": "high",
        "price_per_hour": 2.40,
    },
    "h100-sxm": {
        "model": "NVIDIA H100 SXM",
        "flops_fp16": 989.0,
        "tdp_watts": 700,
        "flops_class": "ultra",
        "price_per_hour": 8.00,
    },
    "h100-pcie": {
        "model": "NVIDIA H100 PCIe",
        "flops_fp16": 800.0,
        "tdp_watts": 350,
        "flops_class": "ultra",
        "price_per_hour": 6.50,
    },
    "h200-sxm": {
        "model": "NVIDIA H200 SXM",
        "flops_fp16": 989.0,
        "tdp_watts": 700,
        "flops_class": "ultra",
        "price_per_hour": 10.00,
    },
}

_FLOPS_CLASS_MAP = {k: v["flops_class"] for k, v in _NVIDIA_CATALOG.items()}


class NvidiaAdapter(HardwareAdapter):
    vendor = "nvidia"

    def __init__(self) -> None:
        self._api_key = os.getenv("NVIDIA_API_KEY", "")
        self._base_url = os.getenv("NVIDIA_CLOUD_BASE_URL", "")
        if not self._api_key or not self._base_url:
            log.warning(
                "nvidia_adapter_unconfigured",
                reason="NVIDIA_API_KEY or NVIDIA_CLOUD_BASE_URL not set",
            )

    async def get_available_units(self, region: str) -> list[HardwareUnit]:
        if not self._api_key or not self._base_url:
            return []
        units: list[HardwareUnit] = []
        for unit_id, spec in _NVIDIA_CATALOG.items():
            units.append(
                HardwareUnit(
                    id=f"nvidia:{unit_id}:{region}",
                    vendor="nvidia",
                    model=spec["model"],
                    region=region,
                    available=True,
                    price_per_hour=spec["price_per_hour"],
                    flops_fp16=spec["flops_fp16"],
                    tdp_watts=spec["tdp_watts"],
                )
            )
        log.debug("nvidia_units_fetched", region=region, count=len(units))
        return units

    async def get_price_per_hour(self, unit_id: str, region: str) -> float:
        key = unit_id.split(":")[-2] if unit_id.count(":") >= 2 else unit_id
        spec = _NVIDIA_CATALOG.get(key)
        return spec["price_per_hour"] if spec else 0.0

    def get_flops_class(self, unit_id: str) -> str:
        key = unit_id.split(":")[-2] if unit_id.count(":") >= 2 else unit_id
        return _FLOPS_CLASS_MAP.get(key, "unknown")
