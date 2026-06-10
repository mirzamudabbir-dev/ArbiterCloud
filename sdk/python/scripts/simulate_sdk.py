"""End-to-end workload simulation using CarbonClient SDK.

Usage:
    CARBONCTL_BASE_URL=https://arbiter-backend.fly.dev \
    CARBONCTL_API_KEY=cpk_... \
    python scripts/simulate_sdk.py
"""
from __future__ import annotations

import os
import time
from datetime import datetime, timedelta, timezone

from rich.console import Console
from rich.table import Table

from carbon_sdk import (
    CarbonClient,
    DataRequestResponse,
    RecommendationResponse,
    RunReport,
    WorkloadSubmit,
)
from carbon_sdk.models import SLAConfig

BASE_URL = os.environ["CARBONCTL_BASE_URL"]
API_KEY = os.environ["CARBONCTL_API_KEY"]

console = Console()


def poll_ready(client: CarbonClient, workload_id: str, max_wait: int = 60) -> str:
    console.print(f"  Polling workload [bold]{workload_id}[/bold]...", end="")
    deadline = time.time() + max_wait
    while time.time() < deadline:
        w = client.get_workload(workload_id)
        if w.status in ("recommendation_ready", "data_requested", "error", "failed"):
            console.print(f" [green]{w.status}[/green]")
            return w.status
        console.print(".", end="")
        time.sleep(2)
    console.print(" [red]timed out[/red]")
    return "timeout"


def main() -> None:
    with CarbonClient(api_key=API_KEY, base_url=BASE_URL) as client:

        # ── Step 1: catalog lookup ────────────────────────────────────────────
        console.rule("[bold]Step 1 — Catalog lookup")
        models = client.list_models()
        hardware = client.list_hardware()

        model = next((m for m in models if m.name == "mistral-7b"), models[0])
        # Baseline: A100-SXM4-40GB in us-east-1 (high TDP, dirty grid)
        hw_baseline = next(
            (h for h in hardware if h.model == "A100-SXM4-40GB"), hardware[0]
        )

        mt = Table(title="Catalog snapshot", show_header=True)
        mt.add_column("Type"); mt.add_column("Name"); mt.add_column("ID")
        mt.add_row("Model", model.name, str(model.id))
        mt.add_row("Hardware (baseline)", hw_baseline.model, str(hw_baseline.id))
        console.print(mt)

        # ── Step 2: submit workload ───────────────────────────────────────────
        console.rule("[bold]Step 2 — Submit workload")
        workload = WorkloadSubmit(
            name="mistral-7b-sdk-sim-training",
            workload_class="training",
            model_id=model.id,
            framework=model.framework,
            submitted_config={
                "hardware_id": str(hw_baseline.id),
                "hardware_model": hw_baseline.model,
                "region": "us-east-1",
                "precision": "bf16",
                "estimated_duration_hours": 4.0,
            },
            data_location="us-east-1",
            data_size_gb=8.0,
            allowed_regions=["us-east-1", "us-west-2", "eu-north-1", "ca-central-1"],
            sla=SLAConfig(max_cost_usd=500.0),
        )
        submitted = client.submit_workload(workload)
        wt = Table(title="Workload submitted", show_header=True)
        wt.add_column("Field", style="bold"); wt.add_column("Value")
        wt.add_row("ID", submitted.id)
        wt.add_row("Name", submitted.name)
        wt.add_row("Class", submitted.workload_class)
        wt.add_row("Status", submitted.status)
        console.print(wt)

        # ── Step 3: wait for optimizer ────────────────────────────────────────
        console.rule("[bold]Step 3 — Wait for optimizer")
        final_status = poll_ready(client, submitted.id)
        if final_status == "timeout":
            console.print("[red]Optimizer did not finish in time — aborting.[/red]")
            return

        # ── Step 4: fetch result ──────────────────────────────────────────────
        console.rule("[bold]Step 4 — Optimizer result")
        result = client.get_recommendation(submitted.id)

        if isinstance(result, DataRequestResponse):
            dt = Table(title="Data Request (no recommendation)", show_header=True)
            dt.add_column("Field", style="bold"); dt.add_column("Value")
            dt.add_row("Reason", result.reason)
            dt.add_row("Suggested action", result.suggested_action)
            dt.add_row("Blocking", str(result.blocking_recommendation))
            console.print(dt)
            console.print("[yellow]Confidence below threshold — skipping run report.[/yellow]")
            return

        assert isinstance(result, RecommendationResponse)
        baseline = result.naive_default_baseline
        rec_cfg = result.config

        rt = Table(title="Recommendation vs Baseline", show_header=True)
        rt.add_column("Metric", style="bold")
        rt.add_column("Baseline (naive-default)")
        rt.add_column("Recommendation")
        rt.add_column("Δ")

        def _delta(pred: float | None, base: float | None) -> str:
            if pred is None or base is None or base == 0:
                return "—"
            pct = (pred - base) / base * 100
            color = "green" if pct < 0 else "red"
            return f"[{color}]{pct:+.1f}%[/{color}]"

        rt.add_row(
            "CO₂e (kg)",
            f"{baseline.predicted_co2e_kg:.4f}" if baseline.predicted_co2e_kg else "—",
            f"{result.predicted_co2e_kg:.4f}",
            _delta(result.predicted_co2e_kg, baseline.predicted_co2e_kg),
        )
        rt.add_row(
            "Cost (USD)",
            f"${baseline.predicted_cost_usd:.4f}" if baseline.predicted_cost_usd else "—",
            f"${result.predicted_cost_usd:.4f}",
            _delta(result.predicted_cost_usd, baseline.predicted_cost_usd),
        )
        rt.add_row(
            "Egress (USD)",
            f"${baseline.predicted_egress_cost_usd:.4f}" if baseline.predicted_egress_cost_usd else "—",
            f"${result.predicted_egress_cost_usd:.4f}",
            _delta(result.predicted_egress_cost_usd, baseline.predicted_egress_cost_usd),
        )
        rt.add_row("Confidence", "—", f"{result.confidence:.2f}", "—")
        rt.add_row("Hardware", str(baseline.config.get("hardware_model", "—")), str(rec_cfg.get("hardware_model", rec_cfg.get("hardware_id", "—"))), "—")
        rt.add_row("Region", str(baseline.config.get("region", "—")), str(rec_cfg.get("region", "—")), "—")
        console.print(rt)
        console.print(f"  [italic]{result.explanation}[/italic]")

        # ── Step 5: report actuals (with realistic +7% / -3% noise) ──────────
        console.rule("[bold]Step 5 — Report actuals")
        now = datetime.now(timezone.utc)
        duration_h = float(workload.submitted_config.get("estimated_duration_hours", 4.0))

        actual_co2e    = result.predicted_co2e_kg    * 1.07
        actual_cost    = result.predicted_cost_usd   * 0.97
        actual_latency = (result.predicted_latency_ms or duration_h * 3_600_000) * 1.04
        actual_energy  = actual_co2e / 0.03  # back-derive at 30 gCO₂/kWh

        run = RunReport(
            started_at=now - timedelta(hours=duration_h),
            finished_at=now,
            hardware_used=str(rec_cfg.get("hardware_model", rec_cfg.get("hardware_id", "unknown"))),
            region=str(rec_cfg.get("region", "us-east-1")),
            actual_co2e_kg=actual_co2e,
            actual_cost_usd=actual_cost,
            actual_latency_ms=actual_latency,
            actual_energy_kwh=actual_energy,
        )
        client.report_run(submitted.id, run)

        vt = Table(title="Prediction accuracy", show_header=True)
        vt.add_column("Metric", style="bold")
        vt.add_column("Predicted")
        vt.add_column("Actual")
        vt.add_column("Variance")

        def _var(actual: float, predicted: float) -> str:
            v = (actual - predicted) / predicted * 100
            color = "green" if abs(v) <= 15 else "red"
            return f"[{color}]{v:+.1f}%[/{color}]"

        vt.add_row("CO₂e (kg)",  f"{result.predicted_co2e_kg:.4f}",    f"{actual_co2e:.4f}",    _var(actual_co2e, result.predicted_co2e_kg))
        vt.add_row("Cost (USD)", f"${result.predicted_cost_usd:.4f}",   f"${actual_cost:.4f}",   _var(actual_cost, result.predicted_cost_usd))
        vt.add_row("Latency (ms)", f"{result.predicted_latency_ms or 0:.0f}", f"{actual_latency:.0f}", _var(actual_latency, result.predicted_latency_ms or 1))
        console.print(vt)

        # ── Step 6: shadow savings report ────────────────────────────────────
        console.rule("[bold]Step 6 — Shadow savings report")
        report = client.shadow_savings_report()

        st = Table(title="Shadow Savings", show_header=True)
        st.add_column("Field", style="bold"); st.add_column("Value")
        period_to = report.shadow_period_to or "ongoing"
        st.add_row("Period", f"{report.shadow_period_from}  →  {period_to}")
        st.add_row("Total CO₂e saved (kg)", f"{report.total_carbon_savings_kg:.4f}")
        st.add_row("Total cost saved (USD)", f"${report.total_cost_savings_usd:.2f}")
        console.print(st)

        if report.by_class:
            ct = Table(title="By Workload Class", show_header=True)
            ct.add_column("Class", style="bold")
            ct.add_column("Recs")
            ct.add_column("CO₂e saved (kg)")
            ct.add_column("Cost saved (USD)")
            for row in report.by_class:
                ct.add_row(
                    str(row.get("workload_class", "—")),
                    str(row.get("recommendation_count", "—")),
                    f"{row.get('carbon_savings_kg', 0):.4f}",
                    f"${row.get('cost_savings_usd', 0):.2f}",
                )
            console.print(ct)

        console.rule("[bold green]Simulation complete")


if __name__ == "__main__":
    main()
