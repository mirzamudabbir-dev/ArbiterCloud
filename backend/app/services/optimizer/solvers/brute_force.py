"""Brute-force solver: enumerate all (hardware, region) pairs, score, rank (§5.5 MVP solver)."""
import time
import uuid
from dataclasses import dataclass, field

import structlog
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.adapters.hardware.registry import HardwareRegistry
from app.core.metrics import solver_latency_seconds
from app.models.carbon import Region
from app.models.catalog import EfficiencyProfile, Hardware
from app.models.workload import Workload
from app.services.optimizer.equivalence import score_equivalent_hardware
from app.services.optimizer.locality import (
    compute_edge_locality_bonus,
    compute_egress_cost,
    compute_locality_penalty,
    is_region_compliant,
)
from app.services.optimizer.scoring import ObjectiveWeights, score_candidates
from app.services.similarity import find_nearest_profile

log = structlog.get_logger()

_COST_PER_KWH_USD = 0.10
_UTIL_HEURISTIC = 0.70

_CLASS_UTILIZATION: dict[str, float] = {
    "latency_critical_inference": 0.90,
    "background_inference":       0.60,
    "training":                   0.88,
    "fine_tuning":                0.78,
    "eval_experiment":            0.65,
}


@dataclass
class CandidateSolution:
    hardware_id: uuid.UUID
    hardware_model: str
    region_code: str
    energy_kwh: float
    co2e_kg: float
    cost_usd: float
    egress_cost_usd: float
    latency_ms: float
    confidence: float
    locality_penalty: float
    score: float = field(default=0.0)
    node_type: str = field(default="cloud")
    edge_node_id: str | None = field(default=None)
    profile_source: str = field(default="efficiency_profile")


def _estimate_confidence(delta: float) -> float:
    if delta == 0.0:
        return 0.0  # caller uses ep.confidence_floor for exact match
    if delta < 0.5:
        return max(0.4, 0.6 - delta)
    return 0.3


async def _load_source_egress_rates(
    data_location: str,
    all_regions: list[Region],
) -> dict[str, float]:
    source = next((r for r in all_regions if r.code == data_location), None)
    if source is None:
        return {}
    return {k: float(v) for k, v in source.egress_cost_per_gb.items()}  # type: ignore[arg-type]


async def brute_force_solve(
    workload: Workload,
    db: AsyncSession,
    weights: ObjectiveWeights,
    carbon_gco2_per_kwh: float = 380.0,
    registry: HardwareRegistry | None = None,
    is_unidentified: bool = False,
) -> list[CandidateSolution]:
    """Generate, filter, score, and rank all compliant (hardware, region) candidates."""
    _t0 = time.perf_counter()
    hw_result = await db.execute(select(Hardware))
    all_hardware = list(hw_result.scalars().all())

    region_result = await db.execute(select(Region))
    all_regions = list(region_result.scalars().all())

    compliant_regions = [
        r for r in all_regions if is_region_compliant(r.code, workload.allowed_regions)
    ]

    if not compliant_regions or not all_hardware:
        log.info(
            "brute_force_no_candidates",
            workload_id=workload.id,
            compliant_region_count=len(compliant_regions),
            hardware_count=len(all_hardware),
        )
        return []

    source_egress_rates = await _load_source_egress_rates(workload.data_location, all_regions)
    duration_h = float(workload.submitted_config.get("estimated_duration_hours") or 1.0)  # type: ignore[arg-type]
    latency_ms = duration_h * 3_600_000.0

    sla = workload.sla or {}
    max_cost_sla: float | None = (
        float(sla["max_cost_usd"]) if sla.get("max_cost_usd") is not None else None  # type: ignore[arg-type]
    )
    max_latency_sla: float | None = (
        float(sla["max_latency_ms"]) if sla.get("max_latency_ms") is not None else None  # type: ignore[arg-type]
    )

    # Pre-compute per-hardware profiles once; find_nearest_profile depends only on
    # (model_id, hw.id), not on region, so calling it inside the region loop is O(hw×regions).
    # Skipped entirely for unidentified workloads (§IND-6) — there is no model to
    # match against, and the hardware-equivalence path scores candidates differently.
    profile_cache: dict[uuid.UUID, tuple[EfficiencyProfile | None, float]] = {}
    current_hw: Hardware | None = None
    if is_unidentified:
        hw_by_id = {hw.id: hw for hw in all_hardware}
        raw_hardware_id = workload.submitted_config.get("hardware_id")
        current_hw_id = uuid.UUID(str(raw_hardware_id)) if raw_hardware_id is not None else None
        if current_hw_id is not None:
            current_hw = hw_by_id.get(current_hw_id)
            if current_hw is None:
                current_hw = await db.get(Hardware, current_hw_id)
    else:
        for hw in all_hardware:
            profile_cache[hw.id] = await find_nearest_profile(workload.model_id, hw.id, db)

    workload_class = str(workload.workload_class)
    raw: list[CandidateSolution] = []

    for hw in all_hardware:
        for region in compliant_regions:
            if is_unidentified:
                eq = score_equivalent_hardware(current_hw, hw.flops_class, hw.memory_gb)
                utilization = _CLASS_UTILIZATION.get(workload_class, _UTIL_HEURISTIC)
                confidence = eq.confidence
                profile_source = "hardware_equivalence"
            else:
                ep, delta = profile_cache[hw.id]
                profile_source = "efficiency_profile"

                if ep is None:
                    utilization = _CLASS_UTILIZATION.get(workload_class, _UTIL_HEURISTIC)
                    confidence = 0.3
                elif delta == 0.0:
                    utilization = ep.avg_utilization
                    confidence = float(ep.confidence_floor)
                elif delta < 0.5:
                    utilization = ep.avg_utilization
                    confidence = _estimate_confidence(delta)
                else:
                    utilization = _CLASS_UTILIZATION.get(workload_class, _UTIL_HEURISTIC)
                    confidence = 0.3

            energy_kwh = (hw.tdp_watts * utilization * duration_h) / 1000.0
            co2e_kg = energy_kwh * region.avg_gco2_per_kwh / 1000.0
            cost_usd = energy_kwh * _COST_PER_KWH_USD
            egress_cost = compute_egress_cost(
                workload.data_location,
                region.code,
                workload.data_size_gb,
                source_egress_rates,
            )
            locality_pen = compute_locality_penalty(workload.data_location, region.code)

            if max_cost_sla is not None and (cost_usd + egress_cost) > max_cost_sla:
                continue
            if max_latency_sla is not None and latency_ms > max_latency_sla:
                continue

            raw.append(
                CandidateSolution(
                    hardware_id=hw.id,
                    hardware_model=f"{hw.vendor} {hw.model}",
                    region_code=region.code,
                    energy_kwh=energy_kwh,
                    co2e_kg=co2e_kg,
                    cost_usd=cost_usd,
                    egress_cost_usd=egress_cost,
                    latency_ms=latency_ms,
                    confidence=confidence,
                    locality_penalty=locality_pen,
                    profile_source=profile_source,
                )
            )

    # Registry pass: cloud hardware not in the DB catalog, plus on-prem edge nodes.
    # Registry units are already region-specific; confidence is always 0.3
    # (no EfficiencyProfile exists → §5.1 fallback tier).
    if registry is not None:
        for region in compliant_regions:
            units = await registry.get_all_units(region.code)
            for unit in units:
                if not unit.available:
                    continue
                # Edge units have price_per_hour=0.0 (sunk cost); cloud uses spot/on-demand.
                _dur_raw = workload.submitted_config.get("estimated_duration_hours") or 1.0
                duration_h_reg = float(_dur_raw)  # type: ignore[arg-type]
                util_reg = _CLASS_UTILIZATION.get(workload_class, _UTIL_HEURISTIC)
                energy_kwh_reg = (unit.tdp_watts * util_reg * duration_h_reg) / 1000.0
                co2e_kg_reg = energy_kwh_reg * region.avg_gco2_per_kwh / 1000.0
                cost_usd_reg = unit.price_per_hour * duration_h_reg
                egress_cost_reg = compute_egress_cost(
                    workload.data_location,
                    region.code,
                    workload.data_size_gb,
                    source_egress_rates,
                )
                locality_pen_reg = compute_locality_penalty(workload.data_location, region.code)

                is_edge = unit.vendor == "edge"
                if is_edge:
                    locality_pen_reg += compute_edge_locality_bonus(
                        workload.data_location, region.code
                    )

                if max_cost_sla is not None and (cost_usd_reg + egress_cost_reg) > max_cost_sla:
                    continue
                if max_latency_sla is not None and latency_ms > max_latency_sla:
                    continue

                edge_node_id: str | None = None
                if is_edge and unit.id.startswith("edge:"):
                    parts = unit.id.split(":")
                    edge_node_id = parts[1] if len(parts) > 1 else None

                if is_unidentified:
                    eq_reg = score_equivalent_hardware(current_hw, None, None)
                    confidence_reg = eq_reg.confidence
                    profile_source_reg = "hardware_equivalence"
                else:
                    confidence_reg = 0.3
                    profile_source_reg = "efficiency_profile"

                raw.append(
                    CandidateSolution(
                        hardware_id=uuid.uuid5(uuid.NAMESPACE_URL, unit.id),
                        hardware_model=f"{unit.vendor} {unit.model}",
                        region_code=region.code,
                        energy_kwh=energy_kwh_reg,
                        co2e_kg=co2e_kg_reg,
                        cost_usd=cost_usd_reg,
                        egress_cost_usd=egress_cost_reg,
                        latency_ms=latency_ms,
                        confidence=confidence_reg,
                        locality_penalty=locality_pen_reg,
                        node_type="edge" if is_edge else "cloud",
                        edge_node_id=edge_node_id,
                        profile_source=profile_source_reg,
                    )
                )

    if not raw:
        solver_latency_seconds.labels(workload_class=str(workload.workload_class)).observe(
            time.perf_counter() - _t0
        )
        return []

    scores = score_candidates(
        costs=[c.cost_usd for c in raw],
        co2es=[c.co2e_kg for c in raw],
        egress_costs=[c.egress_cost_usd for c in raw],
        locality_penalties=[c.locality_penalty for c in raw],
        weights=weights,
    )
    for candidate, s in zip(raw, scores):
        candidate.score = s

    raw.sort(key=lambda c: c.score)
    solver_latency_seconds.labels(workload_class=str(workload.workload_class)).observe(
        time.perf_counter() - _t0
    )
    return raw
