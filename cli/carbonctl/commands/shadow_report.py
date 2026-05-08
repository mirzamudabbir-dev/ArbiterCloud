from __future__ import annotations

from typing import Annotated

import httpx
import typer
from rich.console import Console
from rich.table import Table

from carbon_sdk import CarbonClient, CarbonSDKError
from carbonctl.config import resolve_api_key, resolve_base_url

app = typer.Typer()
console = Console()


@app.command("shadow-report")
def shadow_report(
    api_key: Annotated[str | None, typer.Option("--api-key", envvar="CARBONCTL_API_KEY")] = None,
    base_url: Annotated[str | None, typer.Option("--base-url", envvar="CARBONCTL_BASE_URL")] = None,
) -> None:
    """Show hypothetical savings accumulated while in shadow mode."""
    try:
        key = resolve_api_key(api_key)
        url = resolve_base_url(base_url)
    except ValueError as exc:
        console.print(f"[red]Config error:[/red] {exc}")
        raise typer.Exit(1)

    try:
        with CarbonClient(api_key=key, base_url=url) as client:
            report = client.shadow_savings_report()
    except (CarbonSDKError, httpx.HTTPError) as exc:
        console.print(f"[red]API error:[/red] {exc}")
        raise typer.Exit(1)

    st = Table(title="Shadow Savings Report", show_header=True)
    st.add_column("Field", style="bold")
    st.add_column("Value")
    st.add_row("Period", f"{report.period_from}  →  {report.period_to}")
    st.add_row("Total workloads", str(report.total_workloads))
    st.add_row("Workloads with recommendation", str(report.workloads_with_recommendation))
    st.add_row("Estimated CO₂e saved (kg)", f"{report.estimated_co2e_savings_kg:.4f}")
    st.add_row("Estimated cost saved (USD)", f"${report.estimated_cost_savings_usd:.2f}")
    console.print(st)

    if report.by_class:
        ct = Table(title="By Workload Class", show_header=True)
        ct.add_column("Class", style="bold")
        ct.add_column("Workloads")
        ct.add_column("CO₂e saved (kg)")
        ct.add_column("Cost saved (USD)")
        for row in report.by_class:
            ct.add_row(
                str(row.get("workload_class", "-")),
                str(row.get("count", "-")),
                f"{row.get('co2e_savings_kg', 0):.4f}",
                f"${row.get('cost_savings_usd', 0):.2f}",
            )
        console.print(ct)
