"""Commands that draft notes."""

from pathlib import Path
from typing import Annotated

import typer

from yarg_pipeline.audio.tempo_finder import TempoFinder
from yarg_pipeline.charting.bass import Bass
from yarg_pipeline.charting.difficulty_reducer import DifficultyReducer
from yarg_pipeline.charting.drum_reducer import DrumReducer
from yarg_pipeline.charting.drum_thinner import Driver
from yarg_pipeline.charting.drums import Drums
from yarg_pipeline.charting.energy_flow import EnergyFlow
from yarg_pipeline.charting.guitar import Guitar
from yarg_pipeline.charting.profile import load_profile
from yarg_pipeline.charting.strum_chooser import KeptStrums
from yarg_pipeline.charting.strum_feel import LightStrums
from yarg_pipeline.charting.vocals import Vocals
from yarg_pipeline.errors import PipelineError
from yarg_pipeline.lyrics.lyric_aligner import LyricAligner
from yarg_pipeline.reaper.charting_project import ChartingProject
from yarg_pipeline.separation.uvr import find_stems
from yarg_pipeline.transcription.lead_line import LeadLine
from yarg_pipeline.transcription.notes import read_notes
from yarg_pipeline.workflows.drafter import Drafter
from yarg_pipeline.workflows.energizer import Energizer

_DRUM_PART = "PART DRUMS"

app = typer.Typer(help="Draft notes into a copy of a project.", no_args_is_help=True)


@app.callback()
def chart() -> None:
    """Draft notes into a copy of a project."""


@app.command()
def drums(
    project: Annotated[Path, typer.Argument(help="The project to copy.")],
    out: Annotated[Path, typer.Argument(help="The new project, in the same folder.")],
    *,
    stem: Annotated[Path, typer.Option(help="The drum stem.")],
    kit: Annotated[Path, typer.Option(help="The folder `audio split --from drums` made from it.")],
    bpm: Annotated[
        float | None,
        typer.Option(help="A steady song's rough tempo, to rebuild the tempo map. Leave out to keep the map."),
    ] = None,
    profile: Annotated[Path | None, typer.Option(help="A file of charting choices. Leave out for the default.")] = None,
) -> None:
    """Draft Expert pro drums."""
    tempo = None if bpm is None else TempoFinder(stem).near(bpm)
    choices = load_profile(profile)
    drafter = Drafter(project, out, tempo, end_s=choices.song.end)
    hit_count = drafter.add(Drums(find_stems(kit), choices.drums))
    drafter.save()
    if tempo:
        typer.echo(f"tempo {tempo.bpm:.3f} BPM, within {tempo.worst_drift_s * 1000:.0f} ms throughout")
    typer.echo(f"{hit_count} hits written to {out}")


@app.command()
def guitar(
    project: Annotated[Path, typer.Argument(help="The project to copy.")],
    out: Annotated[Path, typer.Argument(help="The new project, in the same folder.")],
    *,
    stem: Annotated[Path, typer.Option(help="The guitar stem.")],
    notes: Annotated[Path, typer.Option(help="The file `audio notes` made from it.")],
    rival: Annotated[Path | None, typer.Option(help="The stem of an instrument that leaks into the guitar.")] = None,
    lead: Annotated[
        Path | None, typer.Option(help="The notes of the lead guitar, to follow where the profile says it takes over.")
    ] = None,
    light_strums: Annotated[
        LightStrums | None, typer.Option(help="How light strums feel, throughout. Leave out for the profile's choice.")
    ] = None,
    section: Annotated[
        list[str] | None, typer.Option(help="Chart only this section of the profile, and keep the rest. Can repeat.")
    ] = None,
    profile: Annotated[Path | None, typer.Option(help="A file of charting choices. Leave out for the default.")] = None,
) -> None:
    """Draft Expert guitar, on the beats the project already has."""
    choices = load_profile(profile)
    feel = choices.guitar.model_copy(update={"light_strums": light_strums} if light_strums else {})
    drafter = Drafter(project, out, on_grid=True, end_s=choices.song.end, only=choices.song.spans(section or ()))
    moments = tuple((moment.at, moment.end) for moment in choices.song.leads)
    line = LeadLine(tuple(read_notes(lead)), moments) if lead else None
    strum_count = drafter.add(
        Guitar(stem, read_notes(notes), feel, rival=rival, sections=choices.song.sections, lead=line)
    )
    drafter.save()
    typer.echo(f"{strum_count} strums written to {out}")


@app.command()
def bass(
    project: Annotated[Path, typer.Argument(help="The project to copy.")],
    out: Annotated[Path, typer.Argument(help="The new project, in the same folder.")],
    *,
    stem: Annotated[Path, typer.Option(help="The bass stem.")],
    profile: Annotated[Path | None, typer.Option(help="A file of charting choices. Leave out for the default.")] = None,
) -> None:
    """Draft Expert bass, as single notes on the beats the project already has."""
    choices = load_profile(profile)
    drafter = Drafter(project, out, on_grid=True, end_s=choices.song.end)
    note_count = drafter.add(Bass(stem, choices.bass))
    drafter.save()
    typer.echo(f"{note_count} notes written to {out}")


@app.command()
def vocals(
    project: Annotated[Path, typer.Argument(help="The project to copy.")],
    out: Annotated[Path, typer.Argument(help="The new project, in the same folder.")],
    *,
    stem: Annotated[Path, typer.Option(help="The vocal stem.")],
    words: Annotated[Path, typer.Option(help="The file `lyrics time` made from it.")],
    profile: Annotated[Path | None, typer.Option(help="A file of charting choices. Leave out for the default.")] = None,
) -> None:
    """Draft lead vocals, with a note for each syllable."""
    choices = load_profile(profile)
    drafter = Drafter(project, out, end_s=choices.song.end)
    note_count = drafter.add(Vocals(stem, LyricAligner.read(words), choices.vocals))
    drafter.save()
    typer.echo(f"{note_count} notes written to {out}")


@app.command()
def easier(
    project: Annotated[Path, typer.Argument(help="The project to copy, its Expert notes finished.")],
    out: Annotated[Path, typer.Argument(help="The new project, in the same folder.")],
    *,
    part: Annotated[str, typer.Option(help="The five-lane part, such as PART GUITAR.")],
    kept: Annotated[
        KeptStrums | None, typer.Option(help="Which strums matter most. Leave out for the profile's choice.")
    ] = None,
    profile: Annotated[Path | None, typer.Option(help="A file of charting choices. Leave out for the default.")] = None,
) -> None:
    """Make Hard, Medium and Easy from a part's Expert notes."""
    choices = load_profile(profile).easier
    if part == _DRUM_PART:
        raise PipelineError("drums have rules of their own: use `chart easier-drums`")
    copy = ChartingProject(project)
    reduced = DifficultyReducer(kept or choices.kept, choices.levels(part)).reduced(copy.notes(part), copy.tempo_map)
    if not all(reduced.values()):
        raise PipelineError(f"{part} has no Expert notes")
    for difficulty, strums in reduced.items():
        copy.replace_difficulty(part, difficulty, (note for strum in strums for note in strum.notes(difficulty)))
    copy.save_copy(out)
    typer.echo(", ".join(f"{len(strums)} {name}" for name, strums in reduced.items()) + f" strums written to {out}")


@app.command()
def easier_drums(
    project: Annotated[Path, typer.Argument(help="The project to copy, its Expert drums finished.")],
    out: Annotated[Path, typer.Argument(help="The new project, in the same folder.")],
    *,
    driven_by: Annotated[
        Driver | None, typer.Option(help="What drives the song and stays longest. Leave out for the profile's choice.")
    ] = None,
    profile: Annotated[Path | None, typer.Option(help="A file of charting choices. Leave out for the default.")] = None,
) -> None:
    """Make Hard, Medium and Easy drums from the Expert ones."""
    choices = load_profile(profile).easier.drums
    copy = ChartingProject(project)
    reduced = DrumReducer(driven_by or choices.driven_by, choices.by_name).reduced(
        copy.notes(_DRUM_PART), copy.tempo_map
    )
    if not all(reduced.values()):
        raise PipelineError(f"{_DRUM_PART} has no Expert notes")
    for difficulty, hits in reduced.items():
        copy.replace_difficulty(_DRUM_PART, difficulty, (note for hit in hits for note in hit.notes(difficulty)))
    copy.save_copy(out)
    typer.echo(", ".join(f"{len(hits)} {name}" for name, hits in reduced.items()) + f" hits written to {out}")


@app.command()
def energy(
    project: Annotated[Path, typer.Argument(help="The project to copy, every part and difficulty finished.")],
    out: Annotated[Path, typer.Argument(help="The new project, in the same folder.")],
    *,
    flow: Annotated[
        EnergyFlow | None, typer.Option(help="How often energy comes. Leave out for the profile's choice.")
    ] = None,
    profile: Annotated[Path | None, typer.Option(help="A file of charting choices. Leave out for the default.")] = None,
) -> None:
    """Place energy phrases, solos and drum fills for the whole song, and list them."""
    choices = load_profile(profile)
    if flow:
        choices = choices.model_copy(update={"energy": choices.energy.model_copy(update={"flow": flow})})
    for line in Energizer(project, out, choices).run():
        typer.echo(line)
    typer.echo(f"\nenergy written to {out}")
