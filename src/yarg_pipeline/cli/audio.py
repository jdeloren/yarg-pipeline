"""Commands that split audio and read its notes."""

from pathlib import Path
from typing import Annotated

import typer

from yarg_pipeline import config
from yarg_pipeline.audio.center_filter import CenterFilter
from yarg_pipeline.separation.model_folder import ModelFolder
from yarg_pipeline.separation.stem_splitter import StemSplitter
from yarg_pipeline.separation.uvr import Uvr
from yarg_pipeline.transcription.notes import transcribe

app = typer.Typer(help="Split audio into stems, and read their notes.", no_args_is_help=True)


@app.command()
def split(
    context: typer.Context,
    audio: Annotated[Path, typer.Argument(help="The song, or a stem of it.")],
    out: Annotated[Path, typer.Argument(help="A new or empty folder.")],
    *,
    stems: Annotated[str, typer.Option(help="Which to make, such as bass,guitar. Left out: the usual ones.")] = "",
    source: Annotated[str, typer.Option("--from", help="What the audio is: song, or a stem such as drums.")] = "song",
) -> None:
    """Split a song, or a stem, into the stems you choose."""
    settings = config.load(context.obj)
    splitter = StemSplitter(Uvr(settings.uvr.cli), settings.models)
    usual = settings.usual_stems if source == "song" else splitter.stems_from(source)
    wanted = [name.strip().lower() for name in stems.split(",") if name.strip()] or usual
    for name, path in splitter.split(audio, out, wanted, source=source).items():
        typer.echo(f"{name:8} {path}")


@app.command()
def install_model(
    weights: Annotated[Path, typer.Argument(help="The downloaded .ckpt file.")],
    model_config: Annotated[Path, typer.Argument(help="The .yaml file that came with it.")],
    models_dir: Annotated[Path, typer.Argument(help="UVR's models folder, or a new one.")],
    sha256: Annotated[str | None, typer.Option(help="The checksum its publisher gives.")] = None,
) -> None:
    """Add a downloaded model to a folder UVR can use."""
    name = ModelFolder(models_dir).install(weights, model_config, sha256=sha256)
    typer.echo(f'installed. In the settings: models_dir = "{models_dir.as_posix()}", method = "mdx", model = "{name}"')


@app.command()
def lead(
    stem: Annotated[Path, typer.Argument(help="A stereo guitar stem.")],
    out: Annotated[Path, typer.Argument(help="A new .wav file.")],
) -> None:
    """Take the lead guitar out of a guitar stem, if it sits in the middle and the others to the sides."""
    CenterFilter(stem).write(out)
    typer.echo(f"written to {out}")


@app.command()
def notes(
    stem: Annotated[Path, typer.Argument(help="A stem of one pitched instrument.")],
    out: Annotated[Path, typer.Argument(help="A new .json file.")],
) -> None:
    """List the notes played in a stem."""
    typer.echo(f"{len(transcribe(stem, out))} notes written to {out}")
