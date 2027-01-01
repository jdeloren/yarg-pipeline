"""Puts a hand-made chart on its song's own beat."""

from pathlib import Path
from statistics import median

import numpy as np

from yarg_pipeline.audio.tempo_finder import SteadyTempo
from yarg_pipeline.charting.grid import Grid
from yarg_pipeline.charting.note_fitter import FittedNote, NoteFitter
from yarg_pipeline.errors import PipelineError
from yarg_pipeline.reaper.charting_project import ChartingProject
from yarg_pipeline.reaper.files import require_new_copy


class Retimer:
    """Builds a retimed copy of a project: add each part with its stem, then save.

    The notes keep their lanes, lengths and order, and only their times change.
    """

    def __init__(self, source: Path, target: Path, tempo: SteadyTempo, grid: Grid) -> None:
        """Open a project to copy onto a song's steady tempo."""
        require_new_copy(source, target)
        self._target = target
        self._project = ChartingProject(source)
        self._tempo = tempo
        self._grid = grid
        self._parts: dict[str, list[FittedNote]] = {}

    def add(self, track: str, stem: Path) -> list[FittedNote]:
        """Fit a part's notes to its stem, and return where each goes."""
        fitted = NoteFitter(stem, self._tempo, self._grid).fit(self._project.expert_times_s(track))
        if fitted:
            self._parts[track] = fitted
        return fitted

    def save(self) -> None:
        """Write the copy. Tracks without a stem move by as much as most of the notes do."""
        if not self._parts:
            raise PipelineError("none of the parts has Expert notes to retime")
        self._project.retime(
            self._tempo.bpm,
            first_beat_s=self._tempo.first_beat_s,
            moves={
                track: lambda time_s, notes=notes: self._moved(time_s, notes) for track, notes in self._parts.items()
            },
            otherwise_s=median(note.after_s - note.before_s for notes in self._parts.values() for note in notes),
        )
        self._project.save_copy(self._target)

    @staticmethod
    def _moved(time_s: float, notes: list[FittedNote]) -> float:
        """Return where a time in a part goes: with the notes on either side of it."""
        before = [note.before_s for note in notes]
        moves = [note.after_s - note.before_s for note in notes]
        return time_s + float(np.interp(time_s, before, moves))
