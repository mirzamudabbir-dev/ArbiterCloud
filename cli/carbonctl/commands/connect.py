from __future__ import annotations

from typing import Annotated

import httpx
import typer
from rich.console import Console
from rich.table import Table

from carbon_sdk import CarbonClient, CarbonSDKError, ExternalAccountLinkRead
from carbonctl.config import resolve_api_key, resolve_base_url

app = typer.Typer(help="Connect and inspect external compute accounts.")
console = Console()


@app.command()
def runpod(
    api_key: Annotated[str, typer.Option("--api-key", help="RunPod API key", prompt=True)],
    carbonctl_api_key: Annotated[
        str | None, typer.Option("--carbonctl-api-key", envvar="CARBONCTL_API_KEY")
    ] = None,
    base_url: Annotated[str | None, typer.Option("--base-url", envvar="CARBONCTL_BASE_URL")] = None,
) -> None:
    """Connect a RunPod account (read-only)."""
    try:
        key = resolve_api_key(carbonctl_api_key)
        url = resolve_base_url(base_url)
    except ValueError as exc:
        console.print(f"[red]Config error:[/red] {exc}")
        raise typer.Exit(1)

    try:
        with CarbonClient(api_key=key, base_url=url) as client:
            link = client.connect_runpod(api_key)
    except (CarbonSDKError, httpx.HTTPError) as exc:
        console.print(f"[red]API error:[/red] {exc}")
        raise typer.Exit(1)

    _print_link(link)


@app.command()
def status(
    api_key: Annotated[str | None, typer.Option("--api-key", envvar="CARBONCTL_API_KEY")] = None,
    base_url: Annotated[str | None, typer.Option("--base-url", envvar="CARBONCTL_BASE_URL")] = None,
) -> None:
    """Show the status of the connected RunPod account, if any."""
    try:
        key = resolve_api_key(api_key)
        url = resolve_base_url(base_url)
    except ValueError as exc:
        console.print(f"[red]Config error:[/red] {exc}")
        raise typer.Exit(1)

    try:
        with CarbonClient(api_key=key, base_url=url) as client:
            link = client.get_runpod_link()
    except CarbonSDKError as exc:
        if exc.status == 404:
            console.print("[yellow]No RunPod account connected.[/yellow]")
            raise typer.Exit(0)
        console.print(f"[red]API error:[/red] {exc}")
        raise typer.Exit(1)
    except httpx.HTTPError as exc:
        console.print(f"[red]API error:[/red] {exc}")
        raise typer.Exit(1)

    _print_link(link)


def _print_link(link: ExternalAccountLinkRead) -> None:
    table = Table(title="RunPod account", show_header=True)
    table.add_column("Field", style="bold")
    table.add_column("Value")
    table.add_row("Provider", link.provider)
    table.add_row("External account ID", link.external_account_id)
    table.add_row("Status", link.status)
    table.add_row("Last synced", str(link.last_synced_at) if link.last_synced_at else "never")
    if link.last_sync_error:
        table.add_row("Last sync error", link.last_sync_error)
    table.add_row("Pod count", str(link.pod_count))
    console.print(table)
