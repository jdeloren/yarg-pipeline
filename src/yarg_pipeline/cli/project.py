"""Commands that change REAPER projects."""

from pathlib import Path
from typing import Annotated

import typer

from yarg_pipeline import config
from yarg_pipeline.audio.tempo_finder import TempoFinder
from yarg_pipeline.charting.grid import Grid
from yarg_pipeline.charting.profile import load_profile
from yarg_pipeline.errors import PipelineError
from yarg_pipeline.reaper.charting_project import ChartingProject
from yarg_pipeline.reaper.legacy_project import LegacyProject
from yarg_pipeline.separation.uvr import find_stems
from yarg_pipeline.workflows.project_builder import ProjectBuilder
from yarg_pipeline.workflows.retimer import Retimer

app = typer.Typer(help="Work with REAPER projects.", no_args_is_help=True)

PARTS = {"PART DRUMS": "drums", "PART BASS": "bass", "PART GUITAR": "guitar"}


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
def new(
    context: typer.Context,
    out: Annotated[Path, typer.Argument(help="The new project.")],
    stems: Annotated[Path, typer.Argument(help="The folder `audio split` made from the song.")],
    *,
    template: Annotated[Path | None, typer.Option(help="A project to lay it out like, if not the usual one.")] = None,
    bpm: Annotated[float | None, typer.Option(help="The rough tempo, if it is not found right.")] = None,
    first_bar: Annotated[float | None, typer.Option(help="When the first bar starts in the song, in seconds.")] = None,
) -> None:
    """Start a song's project from its stems: its tempo and bars found, its parts empty."""
    template = template or config.load(context.obj).reaper.template
    if template is None:
        raise PipelineError("say what to lay the project out like: give --template, or add template to [reaper]")
    start = ProjectBuilder(template, find_stems(stems)).build(out, bpm=bpm, first_bar_s=first_bar)
    drift_ms = start.tempo.worst_drift_s * 1000
    typer.echo(f"{start.tempo.bpm:.3f} BPM, never more than {drift_ms:.0f} ms off")
    sureness = "" if start.bar_lead is None else f", {start.bar_lead:.0%} clearer than the next best beat"
    typer.echo(f"the first bar starts {start.first_bar_s:.3f} s into the song{sureness}")
    typer.echo(f"written to {out}")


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


@app.command()
def use_stems(
    project: Annotated[Path, typer.Argument(help="The project to copy.")],
    out: Annotated[Path, typer.Argument(help="The new project, in the same folder.")],
    stems: Annotated[Path, typer.Argument(help="The folder `audio split` made.")],
) -> None:
    """Play the stems in a folder in a copy of a project, in place of its old ones."""
    found = find_stems(stems)
    copy = ChartingProject(project)
    copy.use_stems(found)
    copy.save_copy(out)
    typer.echo(f"{', '.join(found)} now play in {out}")


@app.command()
def outline(
    project: Annotated[Path, typer.Argument(help="The project to copy.")],
    out: Annotated[Path, typer.Argument(help="The new project, in the same folder.")],
    profile: Annotated[Path, typer.Argument(help="The file of charting choices that lists the song's sections.")],
) -> None:
    """Write a song's sections and its end into a copy of a project."""
    song = load_profile(profile).song
    copy = ChartingProject(project)
    copy.outline({section.name: section.at for section in song.sections}, end_s=song.end)
    copy.save_copy(out)
    typer.echo(f"{len(song.sections)} sections written to {out}")


@app.command()
def retime(
    project: Annotated[Path, typer.Argument(help="The project to copy.")],
    out: Annotated[Path, typer.Argument(help="The new project, in the same folder.")],
    stems: Annotated[Path, typer.Argument(help="The folder `audio split` made from the song.")],
    *,
    bpm: Annotated[float, typer.Option(help="The song's rough tempo.")],
    grid: Annotated[str, typer.Option(help="Parts of a beat notes may fall on; the smallest is preferred.")] = "3,4",
) -> None:
    """Put the drums, bass and guitar you charted on the song's own steady beat, in a copy."""
    files = find_stems(stems)
    tempo = TempoFinder(files["drums"]).near(bpm)
    typer.echo(
        f"{tempo.bpm:.3f} BPM, first beat at {tempo.first_beat_s:.3f} s, strays {tempo.worst_drift_s * 1000:.0f} ms"
    )
    retimer = Retimer(project, out, tempo, Grid(tuple(int(part) for part in grid.split(","))))
    for track, stem in PARTS.items():
        notes = retimer.add(track, files[stem])
        unsure = [note for note in notes if note.attack < 1]
        typer.echo(f"{track}: {len(notes)} moved, {len(unsure)} to a quiet spot")
    retimer.save()
    typer.echo(out)
