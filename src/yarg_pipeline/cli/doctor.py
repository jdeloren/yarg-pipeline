"""The command that checks this machine is set up."""

import typer

from yarg_pipeline import config
from yarg_pipeline.workflows.setup_check import SetupCheck


def doctor(context: typer.Context) -> None:
    """Check that UVR, REAPER and the separation models are installed."""
    all_found = True
    for requirement in SetupCheck(config.load(context.obj)).requirements():
        typer.echo(f"{'ok     ' if requirement.is_found else 'MISSING'} {requirement.name}")
        all_found &= requirement.is_found
    if not all_found:
        raise typer.Exit(1)
