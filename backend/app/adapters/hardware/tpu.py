"""Google TPU hardware adapter — v4, v5e, v5p pod slices as schedulable units (§5.5)."""
import os
from typing import TypedDict

import structlog

from app.adapters.hardware.base import HardwareAdapter, HardwareUnit

log = structlog.get_logger()


class _TpuSpec(TypedDict):
    version: str
    chip_count: int
    model: str
    flops_fp16: float
    tdp_watts: int
    flops_class: str
    price_per_hour: float


# Each entry represents one pod-slice configuration (chip_count drives the unit ID).
# Pod slices are individual schedulable units per the spec.
_TPU_CATALOG: list[_TpuSpec] = [
    {
        "version": "v4",
        "chip_count": 8,
        "model": "Google TPU v4 (8 chips)",
        "flops_fp16": 275.0,   # per chip ~34.4 TFLOPS BF16; 8-chip slice
        "tdp_watts": 1200,     # ~150W per chip × 8
        "flops_class": "high",
        "price_per_hour": 7.00,
    },
    {
        "version": "v4",
        "chip_count": 32,
        "model": "Google TPU v4 (32 chips)",
        "flops_fp16": 1100.0,
        "tdp_watts": 4800,
        "flops_class": "ultra",
        "price_per_hour": 28.00,
    },
    {
        "version": "v5e",
        "chip_count": 4,
        "model": "Google TPU v5e (4 chips)",
        "flops_fp16": 630.0,   # ~157 TFLOPS BF16 per chip; 4-chip slice
        "tdp_watts": 600,
        "flops_class": "high",
        "price_per_hour": 5.50,
    },
    {
        "version": "v5e",
        "chip_count": 8,
        "model": "Google TPU v5e (8 chips)",
        "flops_fp16": 1260.0,
        "tdp_watts": 1200,
        "flops_class": "ultra",
        "price_per_hour": 11.00,
    },
    {
        "version": "v5p",
        "chip_count": 8,
        "model": "Google TPU v5p (8 chips)",
        "flops_fp16": 1600.0,
        "tdp_watts": 1600,
        "flops_class": "ultra",
        "price_per_hour": 14.00,
    },
]

_UNIT_KEY_TO_SPEC: dict[str, _TpuSpec] = {
    f"{s['version']}-{s['chip_count']}chip": s for s in _TPU_CATALOG
}
_FLOPS_CLASS_MAP: dict[str, str] = {k: v["flops_class"] for k, v in _UNIT_KEY_TO_SPEC.items()}


class TpuAdapter(HardwareAdapter):
    vendor = "tpu"

    def __init__(self) -> None:
        self._project = os.getenv("GOOGLE_CLOUD_PROJECT", "")
        self._creds = os.getenv("GOOGLE_APPLICATION_CREDENTIALS", "")
        if not self._project or not self._creds:
            log.warning(
                "tpu_adapter_unconfigured",
                reason="GOOGLE_CLOUD_PROJECT or GOOGLE_APPLICATION_CREDENTIALS not set",
            )

    async def get_available_units(self, region: str) -> list[HardwareUnit]:
        if not self._project or not self._creds:
            return []
        units: list[HardwareUnit] = []
        for spec in _TPU_CATALOG:
            slice_key = f"{spec['version']}-{spec['chip_count']}chip"
            units.append(
                HardwareUnit(
                    id=f"tpu:{slice_key}:{region}",
                    vendor="tpu",
                    model=spec["model"],
                    region=region,
                    available=True,
                    price_per_hour=spec["price_per_hour"],
                    flops_fp16=spec["flops_fp16"],
                    tdp_watts=spec["tdp_watts"],
                )
            )
        log.debug("tpu_units_fetched", region=region, count=len(units))
        return units

    async def get_price_per_hour(self, unit_id: str, region: str) -> float:
        # unit_id format: "tpu:v4-8chip:us-central1"
        parts = unit_id.split(":")
        key = parts[1] if len(parts) >= 2 else unit_id
        spec = _UNIT_KEY_TO_SPEC.get(key)
        return spec["price_per_hour"] if spec else 0.0

    def get_flops_class(self, unit_id: str) -> str:
        parts = unit_id.split(":")
        key = parts[1] if len(parts) >= 2 else unit_id
        return _FLOPS_CLASS_MAP.get(key, "unknown")
