"""Asks before anything is sent to the web."""

import sys

import typer

from yarg_pipeline.errors import PipelineError


def allow_web(sites: str, sent: str, *, yes: bool) -> None:
    """Return if the web may be used, by asking unless the answer was given beforehand."""
    if yes:
        return
    if not sys.stdin.isatty():
        raise PipelineError(f"this needs {sites}; add --yes to allow it without being asked")
    try:
        is_allowed = typer.confirm(f"Look on {sites}? Only {sent} are sent.")
    except typer.Abort:
        typer.echo()
        is_allowed = False
    if not is_allowed:
        raise PipelineError("nothing was looked up online; --yes allows it without being asked")
