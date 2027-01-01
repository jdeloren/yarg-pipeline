"""The `yarg-pipeline` command, and the one place an error becomes a message and an exit code."""

import sys
from pathlib import Path
from typing import Annotated, TextIO

import typer

from yarg_pipeline import config
from yarg_pipeline.cli import audio, chart, doctor, lyrics, project, song
from yarg_pipeline.errors import PipelineError

app = typer.Typer(help="Turn a song into a playable YARG chart.", no_args_is_help=True, add_completion=False)
app.add_typer(audio.app, name="audio")
app.add_typer(lyrics.app, name="lyrics")
app.add_typer(project.app, name="project")
app.add_typer(chart.app, name="chart")
app.add_typer(song.app, name="song")
app.command(name="doctor")(doctor.doctor)


@app.callback()
def settings(
    context: typer.Context,
    config_file: Annotated[Path, typer.Option("--config", help="The settings file.")] = config.DEFAULT_FILE,
) -> None:
    """Turn a song into a playable YARG chart."""
    context.obj = config_file


def allow_any_song_title(stream: TextIO) -> None:
    """Let a stream print titles in any script, which Windows' default encoding cannot."""
    reconfigure = getattr(stream, "reconfigure", None)
    if reconfigure is not None:
        reconfigure(encoding="utf-8", errors="replace")


def main() -> None:
    """Run the command line: exit 0 when done, 1 when a check or step fails, 2 when misused."""
    allow_any_song_title(sys.stdout)
    allow_any_song_title(sys.stderr)
    try:
        app()
    except PipelineError as error:
        typer.echo(f"error: {error}", err=True)
        sys.exit(1)
