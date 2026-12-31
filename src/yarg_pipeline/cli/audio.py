"""Commands that split audio and read its notes."""

from pathlib import Path
from typing import Annotated

import typer

from yarg_pipeline import config
from yarg_pipeline.config import SeparationModel
from yarg_pipeline.separation import uvr
from yarg_pipeline.transcription.notes import transcribe

app = typer.Typer(help="Split audio into stems, and read their notes.", no_args_is_help=True)

NewFolder = Annotated[Path, typer.Argument(help="A new or empty folder.")]


@app.command()
def stems(context: typer.Context, song: Annotated[Path, typer.Argument(help="The full song.")], out: NewFolder) -> None:
    """Split a song into its instruments."""
    settings = config.load(context.obj)
    _split(settings.uvr.cli, settings.models.stems, song, out)


@app.command()
def kit(
    context: typer.Context, drum_stem: Annotated[Path, typer.Argument(help="The drum stem.")], out: NewFolder
) -> None:
    """Split a drum stem into kick, snare, toms, hi-hat, ride and crash."""
    settings = config.load(context.obj)
    _split(settings.uvr.cli, settings.models.kit, drum_stem, out)


@app.command()
def notes(
    stem: Annotated[Path, typer.Argument(help="A stem of one pitched instrument.")],
    out: Annotated[Path, typer.Argument(help="A new .json file.")],
) -> None:
    """List the notes played in a stem."""
    typer.echo(f"{len(transcribe(stem, out))} notes written to {out}")


def _split(cli: Path, model: SeparationModel, audio: Path, out: Path) -> None:
    """Split a file and list what came out."""
    for name, path in uvr.separate(cli, model, audio, out).items():
        typer.echo(f"{name:8} {path}")
