"""Commands for finished songs."""

from pathlib import Path
from typing import Annotated

import typer

from yarg_pipeline.yarg.song_folder import check_song_folder

app = typer.Typer(help="Work with YARG song folders.", no_args_is_help=True)


@app.callback()
def song() -> None:
    """Work with YARG song folders."""


@app.command()
def check(folder: Annotated[Path, typer.Argument(help="A YARG song folder.")]) -> None:
    """Find missing difficulties, details and audio, or a chart longer than its song."""
    report = check_song_folder(folder)
    for part, counts in report.note_counts.items():
        typer.echo(f"{part:18}" + "  ".join(f"{difficulty} {count}" for difficulty, count in counts.items()))
    for problem in report.problems:
        typer.echo(f"PROBLEM: {problem}")
    if report.problems:
        raise typer.Exit(1)
