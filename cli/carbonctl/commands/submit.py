from __future__ import annotations

from pathlib import Path
from typing import Annotated, Any

import httpx
import typer
import yaml
from rich.console import Console
from rich.table import Table

from carbon_sdk import CarbonClient, CarbonSDKError, WorkloadSubmit
from carbonctl.config import resolve_api_key, resolve_base_url

app = typer.Typer()
console = Console()


@app.command()
def submit(
    job_file: Annotated[Path, typer.Argument(help="Path to workload YAML file")],
    api_key: Annotated[str | None, typer.Option("--api-key", envvar="CARBONCTL_API_KEY")] = None,
    base_url: Annotated[str | None, typer.Option("--base-url", envvar="CARBONCTL_BASE_URL")] = None,
) -> None:
    """Submit a workload for carbon/cost optimization."""
    if not job_file.exists():
        console.print(f"[red]File not found:[/red] {job_file}")
        raise typer.Exit(1)

    raw: dict[str, Any] = yaml.safe_load(job_file.read_text())

    try:
        workload = WorkloadSubmit.model_validate(raw)
    except Exception as exc:
        console.print(f"[red]Invalid workload YAML:[/red] {exc}")
        raise typer.Exit(1)

    try:
        key = resolve_api_key(api_key)
        url = resolve_base_url(base_url)
    except ValueError as exc:
        console.print(f"[red]Config error:[/red] {exc}")
        raise typer.Exit(1)

    try:
        with CarbonClient(api_key=key, base_url=url) as client:
            result = client.submit_workload(workload)
    except (CarbonSDKError, httpx.HTTPError) as exc:
        console.print(f"[red]API error:[/red] {exc}")
        raise typer.Exit(1)

    table = Table(title="Workload Submitted", show_header=True)
    table.add_column("Field", style="bold")
    table.add_column("Value")
    table.add_row("ID", result.id)
    table.add_row("Name", result.name)
    table.add_row("Class", result.workload_class)
    table.add_row("Status", result.status)
    table.add_row("Created", result.created_at)
    console.print(table)
    console.print(f"\nRun [bold]carbonctl status {result.id}[/bold] to check progress.")
