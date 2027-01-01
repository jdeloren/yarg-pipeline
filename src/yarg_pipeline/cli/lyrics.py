"""Commands that find a song's words and when they are sung."""

from pathlib import Path
from typing import Annotated

import soundfile as sf
import typer

from yarg_pipeline.cli.consent import allow_web
from yarg_pipeline.errors import PipelineError
from yarg_pipeline.lyrics.lyric_aligner import LyricAligner
from yarg_pipeline.lyrics.lyric_sheet import LyricSheet
from yarg_pipeline.lyrics.lyric_site import LyricSite

app = typer.Typer(help="Find a song's words, and when they are sung.", no_args_is_help=True)


@app.command()
def find(
    artist: Annotated[str, typer.Argument(help="Who recorded the song.")],
    title: Annotated[str, typer.Argument(help="Its name.")],
    stem: Annotated[Path, typer.Argument(help="Any stem of the song, to find the version as long as it.")],
    out: Annotated[Path, typer.Argument(help="A new .lrc file, which you can correct.")],
    *,
    yes: Annotated[bool, typer.Option("--yes", "-y", help="Look online without asking.")] = False,
) -> None:
    """Look up a song's lyrics on lrclib.net, which is sent only the artist and the title."""
    if out.exists():
        raise PipelineError(f"{out} already exists")
    try:
        length_s = float(sf.info(stem).duration)
    except (OSError, RuntimeError) as error:
        raise PipelineError(f"{stem} is not readable audio: {error}") from error
    allow_web("lrclib.net", "the artist and the title", yes=yes)
    text = LyricSite().find(artist, title, length_s=length_s)
    out.write_text(text + "\n", encoding="utf-8")
    sheet = LyricSheet.read(out)
    typer.echo(f"{len(sheet.lines)} {'timed ' if sheet.is_timed else ''}lines written to {out}")


@app.command()
def time(
    vocals: Annotated[Path, typer.Argument(help="The vocal stem.")],
    words: Annotated[Path, typer.Argument(help="The lyrics, one sung line on each line: a .txt or .lrc file.")],
    out: Annotated[Path, typer.Argument(help="A new .json file.")],
) -> None:
    """Find when each syllable is sung."""
    sung = LyricAligner(LyricSheet.read(words)).align(vocals, out)
    doubtful = [f"{line[0].text} at {line[0].start_s:.0f} s" for line in LyricAligner.doubtful_lines(sung)]
    typer.echo(f"{len(sung)} syllables written to {out}")
    typer.echo(f"check the lines starting {', '.join(doubtful)}" if doubtful else "no line is in doubt")
