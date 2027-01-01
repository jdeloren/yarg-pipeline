"""Commands that change REAPER projects."""

from pathlib import Path
from typing import Annotated

import typer

from yarg_pipeline.reaper.charting_project import ChartingProject
from yarg_pipeline.reaper.legacy_project import LegacyProject

app = typer.Typer(help="Work with REAPER projects.", no_args_is_help=True)


@app.callback()
def project() -> None:
    """Work with REAPER projects."""


@app.command()
def migrate(old_project: Annotated[Path, typer.Argument(help="A project made with REAPER 4.")]) -> None:
    """Make a REAPER 7 copy of an old project, beside it."""
    target = old_project.with_name(f"{old_project.stem} (Reaper 7).rpp")
    LegacyProject(old_project).save_migrated(target)
    typer.echo(target)


@app.command()
def add_stem(
    project: Annotated[Path, typer.Argument(help="The project to copy.")],
    out: Annotated[Path, typer.Argument(help="The new project, in the same folder.")],
    stem: Annotated[Path, typer.Argument(help="A .wav or .flac as long as the song.")],
    name: Annotated[str, typer.Argument(help="The new track's name.")],
) -> None:
    """Add a stem to a copy of a project, on a muted track in time with the song."""
    copy = ChartingProject(project)
    copy.add_stem(name, stem)
    copy.save_copy(out)
    typer.echo(out)
