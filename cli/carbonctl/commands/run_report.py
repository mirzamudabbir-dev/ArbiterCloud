from __future__ import annotations

from datetime import datetime
from typing import Annotated

import httpx
import typer
from rich.console import Console
from rich.table import Table

from carbon_sdk import CarbonClient, CarbonSDKError
from carbon_sdk.models import RunReport
from carbonctl.config import resolve_api_key, resolve_base_url

app = typer.Typer()
console = Console()


@app.command("run-report")
def run_report(
    workload_id: Annotated[str, typer.Argument(help="Workload UUID to report a run for")],
    started_at: Annotated[str, typer.Option("--started-at", help="ISO-8601 start timestamp")],
    hardware_used: Annotated[str, typer.Option("--hardware-used", help="Hardware identifier used")],
    region: Annotated[str, typer.Option("--region", help="Region where the run executed")],
    finished_at: Annotated[str | None, typer.Option("--finished-at")] = None,
    actual_co2e_kg: Annotated[float | None, typer.Option("--actual-co2e-kg")] = None,
    actual_cost_usd: Annotated[float | None, typer.Option("--actual-cost-usd")] = None,
    actual_latency_ms: Annotated[float | None, typer.Option("--actual-latency-ms")] = None,
    actual_energy_kwh: Annotated[float | None, typer.Option("--actual-energy-kwh")] = None,
    actual_egress_cost_usd: Annotated[float | None, typer.Option("--actual-egress-cost-usd")] = None,
    api_key: Annotated[str | None, typer.Option("--api-key", envvar="CARBONCTL_API_KEY")] = None,
    base_url: Annotated[str | None, typer.Option("--base-url", envvar="CARBONCTL_BASE_URL")] = None,
) -> None:
    """Report actual run metrics for a workload (triggers variance validation)."""
    try:
        key = resolve_api_key(api_key)
        url = resolve_base_url(base_url)
    except ValueError as exc:
        console.print(f"[red]Config error:[/red] {exc}")
        raise typer.Exit(1)

    try:
        started = datetime.fromisoformat(started_at)
        finished = datetime.fromisoformat(finished_at) if finished_at else None
    except ValueError as exc:
        console.print(f"[red]Invalid timestamp:[/red] {exc}")
        raise typer.Exit(1)

    run = RunReport(
        started_at=started,
        hardware_used=hardware_used,
        region=region,
        finished_at=finished,
        actual_co2e_kg=actual_co2e_kg,
        actual_cost_usd=actual_cost_usd,
        actual_latency_ms=actual_latency_ms,
        actual_energy_kwh=actual_energy_kwh,
        actual_egress_cost_usd=actual_egress_cost_usd,
    )

    try:
        with CarbonClient(api_key=key, base_url=url) as client:
            result = client.report_run(workload_id, run)
    except (CarbonSDKError, httpx.HTTPError) as exc:
        console.print(f"[red]API error:[/red] {exc}")
        raise typer.Exit(1)

    t = Table(title="Run Report Submitted", show_header=True)
    t.add_column("Field", style="bold")
    t.add_column("Value")
    t.add_row("Run ID", str(result.get("id", "-")))
    t.add_row("Workload ID", str(result.get("workload_id", workload_id)))
    t.add_row("Started at", str(result.get("started_at", started_at)))
    t.add_row("Hardware used", str(result.get("hardware_used", hardware_used)))
    t.add_row("Region", str(result.get("region", region)))
    if result.get("actual_co2e_kg") is not None:
        t.add_row("Actual CO₂e (kg)", f"{result['actual_co2e_kg']:.4f}")
    if result.get("actual_cost_usd") is not None:
        t.add_row("Actual cost (USD)", f"${result['actual_cost_usd']:.2f}")
    if result.get("actual_latency_ms") is not None:
        t.add_row("Actual latency (ms)", f"{result['actual_latency_ms']:.0f}")
    console.print(t)
