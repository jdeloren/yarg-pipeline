"""Starts a charting project for a song from its stems alone."""

from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from yarg_pipeline.audio.bar_finder import BarFinder
from yarg_pipeline.audio.tempo_finder import SteadyTempo, TempoFinder
from yarg_pipeline.errors import PipelineError
from yarg_pipeline.reaper.charting_project import ChartingProject


@dataclass(frozen=True)
class SongStart:
    """The tempo a project was given, where its first bar starts in the song, and how sure that bar line is."""

    tempo: SteadyTempo
    first_bar_s: float
    bar_lead: float | None


class ProjectBuilder:
    """Finds a song's tempo and bars, and lays its stems out in a copy of a project that serves as a template."""

    _BEAT_STEM = "drums"
    _HARMONY_STEMS = ("bass", "guitar", "piano", "other")

    def __init__(self, template: Path, stems: Mapping[str, Path]) -> None:
        """Take the template and the stems of a song."""
        if self._BEAT_STEM not in stems:
            raise PipelineError("the stems need drums, to find the beat")
        self._template = template
        self._stems = stems

    def build(self, target: Path, *, bpm: float | None = None, first_bar_s: float | None = None) -> SongStart:
        """Write the project, finding the tempo and the first bar unless they are given."""
        finder = TempoFinder(self._stems[self._BEAT_STEM])
        tempo = finder.find() if bpm is None else finder.near(bpm)
        lead = None
        if first_bar_s is None:
            bar = BarFinder([self._stems[name] for name in self._HARMONY_STEMS if name in self._stems])
            found = bar.first_bar(tempo)
            first_bar_s, lead = found.at_s, found.lead
        project = ChartingProject(self._template)
        project.begin_song(self._stems, bpm=tempo.bpm, first_beat_s=first_bar_s)
        project.save_new(target)
        return SongStart(tempo, first_bar_s, lead)
