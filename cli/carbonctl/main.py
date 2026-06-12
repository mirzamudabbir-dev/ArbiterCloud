from __future__ import annotations

import typer

from carbonctl.commands import connect as connect_commands
from carbonctl.commands import pods as pods_commands
from carbonctl.commands.report import report
from carbonctl.commands.run_report import run_report
from carbonctl.commands.shadow_report import shadow_report
from carbonctl.commands.status import status
from carbonctl.commands.submit import submit

app = typer.Typer(
    name="carbonctl",
    help="Carbon optimization CLI — submit workloads, check status, view shadow savings.",
    no_args_is_help=True,
)

app.command("submit")(submit)
app.command("status")(status)
app.command("shadow-report")(shadow_report)
app.command("run-report")(run_report)
app.command("report")(report)
app.add_typer(connect_commands.app, name="connect")
app.add_typer(pods_commands.app, name="pods")


if __name__ == "__main__":
    app()
