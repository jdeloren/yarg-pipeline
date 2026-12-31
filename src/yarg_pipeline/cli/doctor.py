"""The command that checks this machine is set up."""

from collections.abc import Iterator

import typer

from yarg_pipeline import config
from yarg_pipeline.config import Config
from yarg_pipeline.separation import uvr


def doctor(context: typer.Context) -> None:
    """Check that UVR, REAPER and the separation models are installed."""
    all_found = True
    for name, found in _requirements(config.load(context.obj)):
        typer.echo(f"{'ok     ' if found else 'MISSING'} {name}")
        all_found &= found
    if not all_found:
        raise typer.Exit(1)


def _requirements(settings: Config) -> Iterator[tuple[str, bool]]:
    """Yield everything the pipeline needs and whether it is there."""
    cli = settings.uvr.cli
    yield f"REAPER: {settings.reaper.exe}", settings.reaper.exe.is_file()
    yield f"UVR command line: {cli}", cli.is_file()
    for use, model in (("stem", settings.models.stems), ("drum kit", settings.models.kit)):
        yield f"{use} model: {model.model}", cli.is_file() and uvr.is_installed(cli, model)
