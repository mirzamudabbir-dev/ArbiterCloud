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


@app.command()
def report(
    from_date: Annotated[str, typer.Option("--from", help="Start date (YYYY-MM-DD)")],
    to_date: Annotated[str, typer.Option("--to", help="End date (YYYY-MM-DD)")],
    api_key: Annotated[str | None, typer.Option("--api-key", envvar="CARBONCTL_API_KEY")] = None,
    base_url: Annotated[str | None, typer.Option("--base-url", envvar="CARBONCTL_BASE_URL")] = None,
) -> None:
    """Fetch aggregate metrics for a time period."""
    try:
        key = resolve_api_key(api_key)
        url = resolve_base_url(base_url)
    except ValueError as exc:
        console.print(f"[red]Config error:[/red] {exc}")
        raise typer.Exit(1)

    try:
        with CarbonClient(api_key=key, base_url=url) as client:
            resp = client._client.get(f"/reports/summary?from={from_date}&to={to_date}")
            client._raise_for_error(resp)
            data = resp.json()
    except (CarbonSDKError, httpx.HTTPError) as exc:
        console.print(f"[red]API error:[/red] {exc}")
        raise typer.Exit(1)

    rt = Table(title=f"Report: {from_date} → {to_date}", show_header=True)
    rt.add_column("Metric", style="bold")
    rt.add_column("Value")
    for key_name, val in data.items():
        rt.add_row(key_name, str(val))
    console.print(rt)
