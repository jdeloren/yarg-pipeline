"""Commands that draft notes."""

from pathlib import Path
from typing import Annotated

import typer

from yarg_pipeline.charting.profile import load_profile
from yarg_pipeline.separation.uvr import find_stems
from yarg_pipeline.workflows.drum_draft import DrumDraftRequest, draft_drums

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
    kit: Annotated[Path, typer.Option(help="The folder `audio kit` made from it.")],
    bpm: Annotated[
        float | None,
        typer.Option(help="A steady song's rough tempo, to rebuild the tempo map. Leave out to keep the map."),
    ] = None,
    profile: Annotated[Path | None, typer.Option(help="A file of charting choices. Leave out for the default.")] = None,
) -> None:
    """Draft Expert pro drums."""
    draft = draft_drums(DrumDraftRequest(project, out, stem, find_stems(kit), bpm, load_profile(profile).drums))
    if draft.tempo:
        typer.echo(f"tempo {draft.tempo.bpm:.3f} BPM, within {draft.tempo.worst_drift_s * 1000:.0f} ms throughout")
    typer.echo(f"{draft.hit_count} hits written to {out}")
