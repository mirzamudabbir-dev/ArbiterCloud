"""Four-tier workload estimation chain (§5.1): telemetry → catalog → similarity → fallback."""
import uuid

import structlog
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.enums import ProfileSource
from app.models.catalog import Hardware
from app.models.workload import Workload, WorkloadProfile
from app.services.similarity import find_nearest_profile

log = structlog.get_logger()

_UTIL_HEURISTIC = 0.70
_DEFAULT_TDP_WATTS = 400
_COST_PER_KWH_USD = 0.10
_EGRESS_COST_PER_GB = 0.09

_CLASS_UTILIZATION: dict[str, float] = {
    "latency_critical_inference": 0.90,
    "background_inference":       0.60,
    "training":                   0.88,
    "fine_tuning":                0.78,
    "eval_experiment":            0.65,
}


def _extract_hardware_id(workload: Workload) -> uuid.UUID | None:
    raw = workload.submitted_config.get("hardware_id")
    if raw is None:
        return None
    return uuid.UUID(str(raw))


async def _fetch_hardware(hardware_id: uuid.UUID, db: AsyncSession) -> Hardware | None:
    result = await db.execute(select(Hardware).where(Hardware.id == hardware_id))
    return result.scalar_one_or_none()


def _estimate_energy(tdp_watts: int, utilization: float, duration_h: float) -> float:
    return (tdp_watts * utilization * duration_h) / 1000.0


def _build_profile(
    workload: Workload,
    energy_kwh: float,
    confidence: float,
    source: ProfileSource,
    similarity_neighbor_id: uuid.UUID | None,
    carbon_gco2_per_kwh: float,
) -> WorkloadProfile:
    co2e_kg = energy_kwh * carbon_gco2_per_kwh / 1000.0
    cost_usd = energy_kwh * _COST_PER_KWH_USD
    submitted_region = str(workload.submitted_config.get("region") or "")
    egress_cost_usd = (
        0.0
        if submitted_region == workload.data_location
        else workload.data_size_gb * _EGRESS_COST_PER_GB
    )
    return WorkloadProfile(
        tenant_id=workload.tenant_id,
        workload_id=workload.id,
        estimated_energy_kwh=energy_kwh,
        estimated_co2e_kg=co2e_kg,
        estimated_cost_usd=cost_usd,
        estimated_egress_cost_usd=egress_cost_usd,
        confidence=confidence,
        source=source.value,
        similarity_neighbor_id=similarity_neighbor_id,
    )


async def profile_workload(
    workload: Workload,
    db: AsyncSession,
    carbon_gco2_per_kwh: float,
) -> WorkloadProfile:
    """Estimate energy/cost/co2e for a workload using the best available data tier."""
    duration_h = float(workload.submitted_config.get("estimated_duration_hours") or 1.0)  # type: ignore[arg-type]
    hardware_id = _extract_hardware_id(workload)

    # Tier 1: telemetry — actual power draw × duration
    tel_kwh = workload.submitted_config.get("telemetry_kwh")
    if tel_kwh is not None:
        log.info("profiler_telemetry", workload_id=workload.id)
        return _build_profile(
            workload, float(tel_kwh), 0.9, ProfileSource.TELEMETRY, None, carbon_gco2_per_kwh  # type: ignore[arg-type]
        )

    if hardware_id is None:
        log.info("profiler_fallback_no_hardware", workload_id=workload.id)
        utilization = _CLASS_UTILIZATION.get(str(workload.workload_class), _UTIL_HEURISTIC)
        energy_kwh = _estimate_energy(_DEFAULT_TDP_WATTS, utilization, duration_h)
        return _build_profile(
            workload, energy_kwh, 0.2, ProfileSource.FALLBACK, None, carbon_gco2_per_kwh
        )

    # Tier 2/3: catalog exact match or similarity neighbor
    catalog_profile, delta = await find_nearest_profile(workload.model_id, hardware_id, db)
    hardware = await _fetch_hardware(hardware_id, db)
    tdp = hardware.tdp_watts if hardware is not None else _DEFAULT_TDP_WATTS

    if delta == 0.0 and catalog_profile is not None:
        log.info("profiler_model_estimate", workload_id=workload.id)
        energy_kwh = _estimate_energy(tdp, catalog_profile.avg_utilization, duration_h)
        return _build_profile(
            workload, energy_kwh, catalog_profile.confidence_floor,
            ProfileSource.MODEL_ESTIMATE, None, carbon_gco2_per_kwh,
        )

    if catalog_profile is not None and delta < 0.5:
        log.info("profiler_similarity_estimate", workload_id=workload.id, delta=delta)
        energy_kwh = _estimate_energy(tdp, catalog_profile.avg_utilization, duration_h)
        confidence = max(0.4, 0.6 - delta)
        return _build_profile(
            workload, energy_kwh, confidence,
            ProfileSource.SIMILARITY_ESTIMATE, catalog_profile.id, carbon_gco2_per_kwh,
        )

    # Tier 4: TDP-based fallback
    log.info("profiler_fallback", workload_id=workload.id)
    utilization = _CLASS_UTILIZATION.get(str(workload.workload_class), _UTIL_HEURISTIC)
    energy_kwh = _estimate_energy(tdp, utilization, duration_h)
    return _build_profile(
        workload, energy_kwh, 0.3, ProfileSource.FALLBACK, None, carbon_gco2_per_kwh,
    )
