"""End-to-end ArbiterCloud workload simulation.

Submits a realistic AI workload (mistral-7b background_inference on A100-SXM4-40GB in
us-east-1), registers a simulated edge node in us-east-1, and lets the optimizer choose
between cloud and edge. Edge wins because price_per_hour=0 (sunk cost) + co-location
locality bonus.

Against the deployed backend (default):
    fly proxy 5434:5432 -a arbiter-db &
    DATABASE_URL="postgresql+asyncpg://postgres:mudabbirmirza2712@localhost:5434/carbon" \\
    REDIS_URL="redis://default:d9a87208811541fb909e81b95f1b43f1\\
@fly-arbiter-redis.upstash.io:6379" \\
    python scripts/simulate_workload.py

Against local stack:
    docker-compose -f ../infra/docker-compose.yml up -d db redis
    alembic upgrade head && python -m app.db.seed
    python scripts/simulate_workload.py
"""
from __future__ import annotations

import asyncio
import os
import sys
import uuid
from datetime import UTC, datetime, timedelta

# Must be set before any app imports so invite-gate is bypassed
os.environ.setdefault("ARBITER_INVITE_ONLY", "false")

from rich import box
from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from sqlalchemy import select

from app.adapters.hardware.edge import EdgeHardwareAdapter
from app.adapters.hardware.registry import HardwareRegistry
from app.core.enums import OperationalMode
from app.core.security import generate_api_key, hash_api_key
from app.db.session import get_session
from app.models.catalog import AIModel, Hardware
from app.models.edge import EdgeNode
from app.models.recommendation import DataRequest, Recommendation
from app.models.tenant import Tenant
from app.models.user import User
from app.models.workload import Workload, WorkloadRun
from app.schemas.workload import WorkloadCreate, WorkloadRunCreate
from app.services import mode_service
from app.services.optimizer.engine import run_optimization
from app.services.reporting_service import get_shadow_savings
from app.services.validation_service import (
    check_and_demote_if_needed,
    record_validation,
)
from app.services.validation_service import (
    get_summary as get_validation_summary,
)
from app.services.workload_service import apply_recommendation, create_run, submit_workload

console = Console()

_NAIVE_REGION = "us-east-1"
_NAIVE_CARBON_GCO2 = 380.0
_DATA_LOCATION = "us-east-1"   # same as edge node region → locality bonus fires
_DURATION_H = 3.0
_DATA_GB = 5.0

# Confidence threshold override for edge simulation.
# Edge nodes have no EfficiencyProfile → confidence=0.3. We lower the tenant
# threshold to 0.25 so the edge recommendation passes suppression, then restore it.
_EDGE_SIM_THRESHOLD = 0.25


# ── helpers ────────────────────────────────────────────────────────────────────

async def _lookup_catalog() -> tuple[uuid.UUID, uuid.UUID]:
    """Return (mistral-7b model_id, A100-SXM4-40GB hardware_id) from seeded catalog."""
    async with get_session(tenant_id=None) as db:
        model_res = await db.execute(select(AIModel).where(AIModel.name == "mistral-7b"))
        model = model_res.scalar_one()
        hw_res = await db.execute(select(Hardware).where(Hardware.model == "A100-SXM4-40GB"))
        hw = hw_res.scalar_one()
    return model.id, hw.id


_SIM_USER_EMAIL = "mirzadev2712@gmail.com"


async def _lookup_tenant_and_user() -> tuple[Tenant, User]:
    """Fetch the existing tenant and user for the simulation account."""
    async with get_session(tenant_id=None) as db:
        user_res = await db.execute(select(User).where(User.email == _SIM_USER_EMAIL))
        user = user_res.scalar_one()
        tenant_res = await db.execute(select(Tenant).where(Tenant.id == user.tenant_id))
        tenant = tenant_res.scalar_one()
    return tenant, user


async def _register_edge_node(tenant_id: uuid.UUID) -> tuple[EdgeNode, float]:
    """Register a simulated A100-class edge node in us-east-1.

    Returns (node, original_threshold).
    """
    async with get_session(tenant_id=tenant_id) as db:
        node = EdgeNode(
            tenant_id=tenant_id,
            name="sim-edge-us-east-1",
            location="Simulation DC, Ashburn VA",
            region_code="us-east-1",
            status="online",
            hardware_profile=[{
                "vendor": "NVIDIA",
                "model": "L4-edge",
                "count": 1,
                "tdp_watts": 72,       # L4-equivalent: same TDP as cloud L4, sunk cost
                "flops_fp16": 121.0,
            }],
            api_key_hash=hash_api_key(generate_api_key()),
            registered_at=datetime.now(UTC),
        )
        db.add(node)
        await db.flush()
        node_id = node.id

    async with get_session(tenant_id=None) as db:
        result = await db.execute(select(EdgeNode).where(EdgeNode.id == node_id))
        node = result.scalar_one()
    return node


async def _lower_confidence_threshold(tenant_id: uuid.UUID) -> float:
    """Set confidence_threshold to _EDGE_SIM_THRESHOLD. Returns the original value."""
    async with get_session(tenant_id=None) as db:
        t_res = await db.execute(select(Tenant).where(Tenant.id == tenant_id))
        tenant = t_res.scalar_one()
        original = float(tenant.confidence_threshold)
        tenant.confidence_threshold = _EDGE_SIM_THRESHOLD
        await db.flush()
    return original


async def _restore_confidence_threshold(tenant_id: uuid.UUID, original: float) -> None:
    async with get_session(tenant_id=None) as db:
        t_res = await db.execute(select(Tenant).where(Tenant.id == tenant_id))
        tenant = t_res.scalar_one()
        tenant.confidence_threshold = original
        await db.flush()


async def _deregister_edge_node(node_id: uuid.UUID, tenant_id: uuid.UUID) -> None:
    async with get_session(tenant_id=tenant_id) as db:
        result = await db.execute(
            select(EdgeNode).where(EdgeNode.id == node_id).where(EdgeNode.tenant_id == tenant_id)
        )
        node = result.scalar_one()
        node.status = "offline"
        await db.flush()


def _pct_cell(variance: float) -> str:
    sign = "+" if variance >= 0 else ""
    color = "green" if abs(variance) <= 0.15 else "red"
    return f"[{color}]{sign}{variance * 100:.1f}%[/{color}]"


def _target_cell(variance: float) -> str:
    return "[green]✓ < 15%[/green]" if abs(variance) <= 0.15 else "[red]✗ > 15%[/red]"


# ── main simulation ─────────────────────────────────────────────────────────────

async def main() -> None:
    console.print(Panel.fit(
        "[bold cyan]ArbiterCloud — Edge Node Simulation[/bold cyan]\n"
        f"Scenario : mistral-7b  ·  background_inference  ·  "
        f"{_DURATION_H:.0f} h  ·  {_DATA_GB:.0f} GB\n"
        f"Baseline : A100-SXM4-40GB in {_NAIVE_REGION} "
        f"({_NAIVE_CARBON_GCO2:.0f} gCO₂/kWh)  ·  data in {_DATA_LOCATION}\n"
        f"Edge node: L4-edge in {_DATA_LOCATION} (72W · price_per_hour=0 · locality bonus=-0.5)",
        box=box.DOUBLE,
    ))

    # ── 1. Catalog IDs ─────────────────────────────────────────────────────────
    console.print("\n[bold dim]1/10  Catalog lookup[/bold dim]")
    model_id, hw_id = await _lookup_catalog()
    console.print(f"  mistral-7b     → {model_id}")
    console.print(f"  A100-SXM4-40GB → {hw_id}")

    # ── 2. Tenant + user ───────────────────────────────────────────────────────
    console.print("\n[bold dim]2/10  Loading simulation tenant[/bold dim]")
    tenant, user = await _lookup_tenant_and_user()
    console.print(f"  Tenant {tenant.id}  ({tenant.name})  mode={tenant.operational_mode}")
    console.print(f"  User   {user.email}")

    # ── 2b. Register edge node + lower confidence threshold ────────────────────
    console.print(
        "\n[bold dim]2b/10  Registering edge node + lowering confidence threshold[/bold dim]"
    )
    edge_node = await _register_edge_node(tenant.id)
    console.print(
        f"  Edge node {edge_node.id}  ({edge_node.name})  "
        f"region={edge_node.region_code}  status={edge_node.status}"
    )
    original_threshold = await _lower_confidence_threshold(tenant.id)
    console.print(
        f"  Confidence threshold: {original_threshold:.2f} → "
        f"[yellow]{_EDGE_SIM_THRESHOLD:.2f}[/yellow] (edge sim override; restored after)"
    )

    # ── 3. Submit workload (naive default) ─────────────────────────────────────
    console.print("\n[bold dim]3/10  Submitting workload with naive-default config[/bold dim]")
    workload_body = WorkloadCreate(
        name="mistral-7b-sim-inference-edge",
        workload_class="background_inference",
        model_id=model_id,
        framework="pytorch",
        submitted_config={
            "hardware_id": str(hw_id),
            "region": _NAIVE_REGION,
            "precision": "bf16",
            "estimated_duration_hours": _DURATION_H,
        },
        sla={"max_cost_usd": 500.0},
        data_location=_DATA_LOCATION,
        data_size_gb=_DATA_GB,
        allowed_regions=["us-east-1", "eu-north-1", "ca-central-1", "us-west-2"],
    )

    async with get_session(tenant_id=tenant.id) as db:
        workload, profile_or_dr = await submit_workload(
            workload_body, tenant, db, carbon_gco2_per_kwh=_NAIVE_CARBON_GCO2
        )

    if isinstance(profile_or_dr, DataRequest):
        console.print(
            "[red]  DataRequest returned — model/hardware not in catalog. "
            "Check seed data.[/red]"
        )
        await _restore_confidence_threshold(tenant.id, original_threshold)
        await _deregister_edge_node(edge_node.id, tenant.id)
        sys.exit(1)

    profile = profile_or_dr
    t_base = Table(title="Naive-Default Baseline Profile", box=box.SIMPLE_HEAD)
    t_base.add_column("Metric", style="bold")
    t_base.add_column("Value")
    t_base.add_row("CO₂e (kg)",    f"{profile.estimated_co2e_kg:.4f}")
    t_base.add_row("Cost (USD)",   f"${profile.estimated_cost_usd:.4f}")
    t_base.add_row("Egress (USD)", f"${profile.estimated_egress_cost_usd:.4f}")
    t_base.add_row("Energy (kWh)", f"{profile.estimated_energy_kwh:.4f}")
    t_base.add_row("Confidence",   f"{profile.confidence:.2f}")
    t_base.add_row("Source",       str(profile.source))
    console.print(t_base)

    # ── 4. Run optimizer inline with EdgeHardwareAdapter ──────────────────────
    console.print("\n[bold dim]4/10  Running optimizer inline (edge registry enabled)[/bold dim]")
    async with get_session(tenant_id=None) as db:
        wl_res = await db.execute(select(Workload).where(Workload.id == workload.id))
        workload_db = wl_res.scalar_one()
        t_res = await db.execute(select(Tenant).where(Tenant.id == tenant.id))
        tenant_db = t_res.scalar_one()

    async with get_session(tenant_id=tenant.id) as db:
        registry = HardwareRegistry()
        registry.register(EdgeHardwareAdapter(db))
        opt_result = await run_optimization(workload_db, tenant_db, db, registry=registry)

    if isinstance(opt_result, DataRequest):
        console.print(
            f"[yellow]  DataRequest: {opt_result.reason} — {opt_result.suggested_action}[/yellow]"
        )
        await _restore_confidence_threshold(tenant.id, original_threshold)
        await _deregister_edge_node(edge_node.id, tenant.id)
        sys.exit(1)

    rec: Recommendation = opt_result
    console.print(
        f"  Recommendation generated  (confidence={rec.confidence:.2f}  "
        f"node_type={rec.config.get('node_type')})"
    )

    # ── 5. Print recommendation + savings ──────────────────────────────────────
    console.print("\n[bold dim]5/10  Optimizer recommendation[/bold dim]")
    rec_region = str(rec.config.get("region", "?"))
    rec_hw = str(rec.config.get("hardware_model", rec.config.get("hardware_id", "?")))
    rec_node_type = str(rec.config.get("node_type", "cloud"))
    rec_edge_id = rec.config.get("edge_node_id")

    baseline = rec.naive_default_baseline
    b_co2e = float(baseline.get("predicted_co2e_kg", 0))
    b_cost = float(baseline.get("predicted_cost_usd", 0))
    co2e_save = b_co2e - rec.predicted_co2e_kg
    cost_save = b_cost - rec.predicted_cost_usd
    co2e_pct = co2e_save / b_co2e * 100 if b_co2e else 0
    cost_pct = cost_save / b_cost * 100 if b_cost else 0

    t_rec = Table(title="Recommendation vs Baseline", box=box.ROUNDED)
    t_rec.add_column("Metric",       style="bold")
    t_rec.add_column("Baseline",     justify="right")
    t_rec.add_column("Recommended",  justify="right")
    t_rec.add_column("Savings",      justify="right")
    t_rec.add_row("Hardware",    "A100-SXM4-40GB", rec_hw, "")
    t_rec.add_row("Region",      _NAIVE_REGION,    rec_region, "")
    t_rec.add_row("Node type",   "cloud",          f"[bold cyan]{rec_node_type}[/bold cyan]", "")
    if rec_edge_id:
        t_rec.add_row("Edge node ID", "—", str(rec_edge_id)[:8] + "…", "")
    t_rec.add_row(
        "CO₂e (kg)",
        f"{b_co2e:.4f}",
        f"{rec.predicted_co2e_kg:.4f}",
        (
            f"[green]{co2e_save:.4f}  (−{co2e_pct:.0f}%)[/green]"
            if co2e_save > 0
            else f"{co2e_save:.4f}"
        ),
    )
    t_rec.add_row(
        "Cost (USD)",
        f"${b_cost:.4f}",
        f"${rec.predicted_cost_usd:.4f}",
        (
            f"[green]${cost_save:.4f}  (−{cost_pct:.0f}%)[/green]"
            if cost_save > 0
            else f"${cost_save:.4f}"
        ),
    )
    t_rec.add_row("Egress (USD)", "—", f"${rec.predicted_egress_cost_usd:.4f}", "")
    t_rec.add_row("Latency (ms)", "—", f"{rec.predicted_latency_ms:.0f}", "")
    t_rec.add_row("Confidence",   "—", f"{rec.confidence:.2f}", "")
    console.print(t_rec)

    expl = rec.explanation
    console.print(f"  [italic dim]{expl[:120]}{'…' if len(expl) > 120 else ''}[/italic dim]")

    # ── 6. Promote to advisory ─────────────────────────────────────────────────
    console.print("\n[bold dim]6/10  Promoting tenant to advisory mode[/bold dim]")
    current_mode = OperationalMode(tenant.operational_mode)
    if current_mode == OperationalMode.SHADOW:
        async with get_session(tenant_id=tenant.id) as db:
            await mode_service.promote(
                tenant.id, OperationalMode.ADVISORY, user.id, "simulation run", db
            )
        async with get_session(tenant_id=None) as db:
            t_res2 = await db.execute(select(Tenant).where(Tenant.id == tenant.id))
            tenant = t_res2.scalar_one()
        console.print(f"  Tenant mode → [bold green]{tenant.operational_mode}[/bold green]")
    else:
        console.print(
            f"  Tenant already in [bold green]{tenant.operational_mode}[/bold green] "
            "— skipping promotion"
        )

    # ── 7. Apply recommendation ────────────────────────────────────────────────
    console.print("\n[bold dim]7/10  Applying recommendation[/bold dim]")
    async with get_session(tenant_id=tenant.id) as db:
        apply_resp = await apply_recommendation(workload.id, tenant, db)
    console.print(
        f"  Applied rec {apply_resp.recommendation_id} "
        f"at {apply_resp.applied_at.strftime('%H:%M:%S UTC')}"
    )

    # ── 8. Simulate actual run ─────────────────────────────────────────────────
    console.print("\n[bold dim]8/10  Simulating actual run metrics[/bold dim]")
    actual_co2e    = rec.predicted_co2e_kg    * 1.07
    actual_cost    = rec.predicted_cost_usd   * 0.97
    actual_latency = rec.predicted_latency_ms * 1.04
    actual_energy  = actual_co2e / 0.03

    run_start = datetime.now(UTC) - timedelta(hours=_DURATION_H)
    run_end   = datetime.now(UTC)

    run_body = WorkloadRunCreate(
        started_at=run_start,
        finished_at=run_end,
        actual_co2e_kg=actual_co2e,
        actual_cost_usd=actual_cost,
        actual_latency_ms=actual_latency,
        actual_energy_kwh=actual_energy,
        hardware_used=rec_hw,
        region=rec_region,
    )

    async with get_session(tenant_id=tenant.id) as db:
        run = await create_run(workload.id, tenant.id, run_body, db)

    console.print(f"  Run {run.id}")
    console.print(
        f"  actual_co2e={actual_co2e:.4f} kg   actual_cost=${actual_cost:.4f}   "
        f"actual_latency={actual_latency:.0f} ms"
    )

    # ── 9. Record validation inline ────────────────────────────────────────────
    console.print("\n[bold dim]9/10  Recording variance validation inline[/bold dim]")
    async with get_session(tenant_id=tenant.id) as db:
        run_res = await db.execute(select(WorkloadRun).where(WorkloadRun.id == run.id))
        run_db = run_res.scalar_one()
        vr = await record_validation(run_db, db)
        demoted = await check_and_demote_if_needed(tenant.id, db)

    if vr is None:
        console.print("[yellow]  Validation skipped — actuals or recommendation missing.[/yellow]")
    else:
        console.print(
            f"  variance_co2e={vr.variance_co2e:+.4f}  "
            f"variance_cost={vr.variance_cost:+.4f}  "
            f"variance_latency={vr.variance_latency:+.4f}"
        )

    if demoted:
        console.print("[red]  ⚠  Auto-demotion triggered (sustained variance > 25%).[/red]")

    # ── Cleanup: restore threshold + deregister edge node ─────────────────────
    console.print(
        "\n[bold dim]Cleanup  Restoring confidence threshold + deregistering edge node[/bold dim]"
    )
    await _restore_confidence_threshold(tenant.id, original_threshold)
    await _deregister_edge_node(edge_node.id, tenant.id)
    console.print(f"  Confidence threshold restored → {original_threshold:.2f}")
    console.print(f"  Edge node {edge_node.id} → offline")

    # ── 10. Final report ───────────────────────────────────────────────────────
    console.print("\n[bold]10/10  Final report[/bold]\n")

    if vr is not None:
        t_var = Table(title="Prediction Accuracy", box=box.ROUNDED)
        t_var.add_column("Metric",       style="bold")
        t_var.add_column("Predicted",    justify="right")
        t_var.add_column("Actual",       justify="right")
        t_var.add_column("Variance",     justify="right")
        t_var.add_column("Target",       justify="center")

        actual_co2e_shown = rec.predicted_co2e_kg  * (1 + vr.variance_co2e)
        actual_cost_shown = rec.predicted_cost_usd * (1 + vr.variance_cost)
        actual_lat_shown  = rec.predicted_latency_ms * (1 + vr.variance_latency)

        t_var.add_row(
            "CO₂e (kg)",
            f"{rec.predicted_co2e_kg:.4f}",
            f"{actual_co2e_shown:.4f}",
            _pct_cell(vr.variance_co2e),
            _target_cell(vr.variance_co2e),
        )
        t_var.add_row(
            "Cost (USD)",
            f"${rec.predicted_cost_usd:.4f}",
            f"${actual_cost_shown:.4f}",
            _pct_cell(vr.variance_cost),
            _target_cell(vr.variance_cost),
        )
        t_var.add_row(
            "Latency (ms)",
            f"{rec.predicted_latency_ms:.0f}",
            f"{actual_lat_shown:.0f}",
            _pct_cell(vr.variance_latency),
            _target_cell(vr.variance_latency),
        )
        console.print(t_var)

    async with get_session(tenant_id=tenant.id) as db:
        savings = await get_shadow_savings(tenant.id, db)

    t_sav = Table(title="Shadow Savings (since tenant creation)", box=box.ROUNDED)
    t_sav.add_column("Field",  style="bold")
    t_sav.add_column("Value")
    period_to = (
        savings.shadow_period_to.strftime("%Y-%m-%d %H:%M UTC")
        if savings.shadow_period_to
        else "ongoing"
    )
    period_from = savings.shadow_period_from.strftime("%Y-%m-%d %H:%M UTC")
    t_sav.add_row("Period", f"{period_from} → {period_to}")
    t_sav.add_row("CO₂e saved (kg)",  f"[green]{savings.total_carbon_savings_kg:.4f}[/green]")
    t_sav.add_row("Cost saved (USD)", f"[green]${savings.total_cost_savings_usd:.4f}[/green]")
    console.print(t_sav)

    if savings.by_class:
        t_bc = Table(title="Savings by Workload Class", box=box.ROUNDED)
        t_bc.add_column("Class",           style="bold")
        t_bc.add_column("Recommendations", justify="right")
        t_bc.add_column("CO₂e saved (kg)", justify="right")
        t_bc.add_column("Cost saved (USD)", justify="right")
        for cls in savings.by_class:
            t_bc.add_row(
                cls.workload_class,
                str(cls.recommendation_count),
                f"{cls.carbon_savings_kg:.4f}",
                f"${cls.cost_savings_usd:.4f}",
            )
        console.print(t_bc)

    async with get_session(tenant_id=tenant.id) as db:
        vsummary = await get_validation_summary(tenant.id, db)

    t_vsm = Table(title="Validation Summary (rolling windows)", box=box.ROUNDED)
    t_vsm.add_column("Window",        style="bold")
    t_vsm.add_column("Records",       justify="right")
    t_vsm.add_column("Mean CO₂e var", justify="right")
    t_vsm.add_column("Mean Cost var", justify="right")
    t_vsm.add_column("Mean Lat var",  justify="right")
    for label, m in [
        ("7-day",  vsummary.variance_7d),
        ("30-day", vsummary.variance_30d),
        ("90-day", vsummary.variance_90d),
    ]:
        t_vsm.add_row(
            label,
            str(m.record_count),
            _pct_cell(m.mean_co2e),
            _pct_cell(m.mean_cost),
            _pct_cell(m.mean_latency),
        )
    console.print(t_vsm)

    sv = vsummary.sustained_variance
    sv_color = "green" if sv <= 0.25 else "red"
    sv_status = "SAFE" if sv <= 0.25 else "DEMOTE TRIGGERED"
    console.print(
        f"\n  Sustained 7-day variance: [{sv_color}]{sv * 100:.1f}% — {sv_status}[/{sv_color}]"
        f"  (threshold: 25%)\n"
    )

    cost_save_str = (
        f"${cost_save:.4f}  (−{cost_pct:.0f}%)" if cost_save > 0 else f"${cost_save:.4f}"
    )
    co2e_save_str = (
        f"{co2e_save:.4f} kg  (−{co2e_pct:.0f}%)" if co2e_save > 0 else f"{co2e_save:.4f} kg"
    )

    console.print(Panel.fit(
        "[bold green]Simulation complete.[/bold green]\n"
        f"  Optimizer recommended [bold]{rec_hw}[/bold] "
        f"([bold cyan]{rec_node_type}[/bold cyan]) in [bold]{rec_region}[/bold].\n"
        f"  Predicted CO₂e savings : [green]{co2e_save_str}[/green]\n"
        f"  Predicted cost savings : [green]{cost_save_str}[/green]\n"
        + (
            f"  Prediction accuracy    : CO₂e {vr.variance_co2e * 100:+.1f}%  ·  "
            f"cost {vr.variance_cost * 100:+.1f}%  ·  "
            f"latency {vr.variance_latency * 100:+.1f}%"
            if vr
            else ""
        ),
        box=box.DOUBLE,
    ))


if __name__ == "__main__":
    asyncio.run(main())
