"""Commands for finished songs."""

from pathlib import Path
from typing import Annotated

import typer

from yarg_pipeline import config
from yarg_pipeline.catalog.found_song import FoundSong
from yarg_pipeline.catalog.music_library import MusicLibrary
from yarg_pipeline.catalog.online_catalog import OnlineCatalog
from yarg_pipeline.charting.profile import load_profile
from yarg_pipeline.cli.consent import allow_web
from yarg_pipeline.errors import PipelineError
from yarg_pipeline.separation.uvr import find_stems
from yarg_pipeline.workflows.con_maker import ConMaker
from yarg_pipeline.workflows.exporter import Exporter
from yarg_pipeline.yarg.song_folder import SongFolder, SongReport
from yarg_pipeline.yarg.song_sheet import SongSheet

app = typer.Typer(help="Work with YARG song folders.", no_args_is_help=True)


@app.callback()
def song() -> None:
    """Work with YARG song folders."""


@app.command()
def check(folder: Annotated[Path, typer.Argument(help="A YARG song folder.")]) -> None:
    """Find missing difficulties, details and audio, or a chart longer than its song."""
    show(SongFolder(folder).check())


@app.command()
def details(
    context: typer.Context,
    artist: Annotated[str, typer.Argument(help="Who recorded the song.")],
    title: Annotated[str, typer.Argument(help="Its name.")],
    out: Annotated[Path, typer.Argument(help="A new .toml file to fill in. The album's cover goes beside it.")],
    *,
    yes: Annotated[bool, typer.Option("--yes", "-y", help="Look online without asking.")] = False,
) -> None:
    """Start a song's details, from the album it first came out on: in your own music, or else online."""
    if out.exists():
        raise PipelineError(f"{out} already exists")
    settings = config.load(context.obj)
    library = MusicLibrary(settings.library.folders)
    for folder in library.missing:
        typer.echo(f"{folder} is not there, so it was not searched")
    found = library.find(artist, title)
    if found is None:
        typer.echo(f"your own music has no original album with {title}")
        allow_web(OnlineCatalog.NAMES, "the artist and the title", yes=yes)
        found = OnlineCatalog().find(artist, title)
    if found is None:
        typer.echo("no album was found online either")
        found = FoundSong(title, artist)
    cover = found.cover.write(out) if found.cover else None
    known = {
        **{name: getattr(found, name) for name in ("title", "artist", "album", "year", "genre", "track")},
        "charter": settings.charter,
        "cover": cover.name if cover else None,
    }
    missing = SongSheet(out).write(known)
    typer.echo(f"written to {out}, from {found.source}; still to fill in: {', '.join(missing)}")


@app.command()
def export(
    project: Annotated[Path, typer.Argument(help="The finished project.")],
    songs: Annotated[Path, typer.Argument(help="The folder of songs to add it to.")],
    *,
    stems: Annotated[Path, typer.Option(help="The folder `audio split` made from the song.")],
    details: Annotated[Path, typer.Option(help="The song's details, from `song details`.")],
    profile: Annotated[Path | None, typer.Option(help="Its charting choices, to find the first chorus.")] = None,
    replace: Annotated[bool, typer.Option(help="Write over the song if it is already there.")] = False,
) -> None:
    """Make a song folder for the game, and check it."""
    exporter = Exporter(project, SongSheet(details).read(), load_profile(profile).song)
    folder, report = exporter.export(songs, find_stems(stems), replace=replace)
    typer.echo(f"written to {folder}")
    show(report)


@app.command()
def con(
    context: typer.Context,
    project: Annotated[Path, typer.Argument(help="The finished project.")],
    folder: Annotated[Path, typer.Argument(help="The folder to put the CON file in.")],
    *,
    stems: Annotated[Path, typer.Option(help="The folder `audio split` made from the song.")],
    details: Annotated[Path, typer.Option(help="The song's details, from `song details`.")],
    profile: Annotated[Path | None, typer.Option(help="Its charting choices, to find the first chorus.")] = None,
    replace: Annotated[bool, typer.Option(help="Write over the file if it is already there.")] = False,
) -> None:
    """Make a Rock Band CON file, which YARG loads too. Magma checks the chart by Rock Band's rules."""
    programs = config.load(context.obj).magma
    if programs is None:
        raise PipelineError("say where Magma and Onyx are: add [magma] to yarg-pipeline.toml")
    maker = ConMaker(project, SongSheet(details).read(), load_profile(profile).song, programs)
    typer.echo("compiling with Magma, which takes about a minute")
    target, remarks = maker.make(folder, find_stems(stems), replace=replace)
    for remark in remarks:
        typer.echo(f"Magma: {remark}")
    typer.echo(f"written to {target}")


def show(report: SongReport) -> None:
    """Print what a song holds, and stop with an error if something is wrong with it."""
    for part, counts in report.note_counts.items():
        typer.echo(f"{part:18}" + "  ".join(f"{difficulty} {count}" for difficulty, count in counts.items()))
    for problem in report.problems:
        typer.echo(f"PROBLEM: {problem}")
    if report.problems:
        raise typer.Exit(1)
