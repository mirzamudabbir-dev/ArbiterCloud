from __future__ import annotations

from typing import Annotated

import httpx
import typer
from rich.console import Console
from rich.table import Table

from carbon_sdk import CarbonClient, CarbonSDKError, DataRequestResponse, RecommendationResponse
from carbonctl.config import resolve_api_key, resolve_base_url

app = typer.Typer()
console = Console()


@app.command()
def status(
    workload_id: Annotated[str, typer.Argument(help="Workload ID")],
    api_key: Annotated[str | None, typer.Option("--api-key", envvar="CARBONCTL_API_KEY")] = None,
    base_url: Annotated[str | None, typer.Option("--base-url", envvar="CARBONCTL_BASE_URL")] = None,
) -> None:
    """Show workload status and optimizer result."""
    try:
        key = resolve_api_key(api_key)
        url = resolve_base_url(base_url)
    except ValueError as exc:
        console.print(f"[red]Config error:[/red] {exc}")
        raise typer.Exit(1)

    try:
        with CarbonClient(api_key=key, base_url=url) as client:
            workload = client.get_workload(workload_id)
            recommendation = client.get_recommendation(workload_id)
    except (CarbonSDKError, httpx.HTTPError) as exc:
        console.print(f"[red]API error:[/red] {exc}")
        raise typer.Exit(1)

    wt = Table(title="Workload", show_header=True)
    wt.add_column("Field", style="bold")
    wt.add_column("Value")
    wt.add_row("ID", workload.id)
    wt.add_row("Name", workload.name)
    wt.add_row("Class", workload.workload_class)
    wt.add_row("Status", workload.status)
    console.print(wt)

    if isinstance(recommendation, RecommendationResponse):
        rt = Table(title="Recommendation", show_header=True)
        rt.add_column("Field", style="bold")
        rt.add_column("Value")
        rt.add_row("Type", "[green]recommendation[/green]")
        rt.add_row("Confidence", f"{recommendation.confidence:.2f}")
        rt.add_row("Predicted CO₂e (kg)", f"{recommendation.predicted_co2e_kg:.4f}")
        rt.add_row("Predicted cost (USD)", f"${recommendation.predicted_cost_usd:.4f}")
        rt.add_row("Predicted egress (USD)", f"${recommendation.predicted_egress_cost_usd:.4f}")
        if recommendation.predicted_latency_ms is not None:
            rt.add_row("Predicted latency (ms)", f"{recommendation.predicted_latency_ms:.0f}")
        rt.add_row("Explanation", recommendation.explanation)
        console.print(rt)
    elif isinstance(recommendation, DataRequestResponse):
        dt = Table(title="Data Request (no recommendation yet)", show_header=True)
        dt.add_column("Field", style="bold")
        dt.add_column("Value")
        dt.add_row("Type", "[yellow]data_request[/yellow]")
        dt.add_row("Reason", recommendation.reason)
        dt.add_row("Suggested action", recommendation.suggested_action)
        dt.add_row("Blocking", str(recommendation.blocking_recommendation))
        console.print(dt)
