from __future__ import annotations

from typing import Annotated

import httpx
import typer
from rich.console import Console

from carbon_sdk import CarbonClient, CarbonSDKError
from carbonctl.config import resolve_api_key, resolve_base_url

app = typer.Typer(help="Manage connected compute account pod syncs.")
console = Console()


@app.command()
def sync(
    api_key: Annotated[str | None, typer.Option("--api-key", envvar="CARBONCTL_API_KEY")] = None,
    base_url: Annotated[str | None, typer.Option("--base-url", envvar="CARBONCTL_BASE_URL")] = None,
) -> None:
    """Trigger a pod sync for the connected RunPod account."""
    try:
        key = resolve_api_key(api_key)
        url = resolve_base_url(base_url)
    except ValueError as exc:
        console.print(f"[red]Config error:[/red] {exc}")
        raise typer.Exit(1)

    try:
        with CarbonClient(api_key=key, base_url=url) as client:
            client.sync_runpod()
    except (CarbonSDKError, httpx.HTTPError) as exc:
        console.print(f"[red]API error:[/red] {exc}")
        raise typer.Exit(1)

    console.print("Sync enqueued.")
