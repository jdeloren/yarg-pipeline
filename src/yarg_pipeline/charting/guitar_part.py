"""A guitar part: the strums a guitarist plays, and the notes that chart them."""

from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass, field, replace
from typing import ClassVar

from yarg_pipeline.charting.fret_mapper import FretMapper
from yarg_pipeline.charting.grid import Grid
from yarg_pipeline.charting.passage import Passage
from yarg_pipeline.charting.quick_runs import QuickRuns
from yarg_pipeline.charting.strum_feel import StrumFeel
from yarg_pipeline.midi import DIFFICULTY_BASE_PITCH, Note
from yarg_pipeline.reaper.tempo_map import TempoMap
from yarg_pipeline.transcription.strum import Strum


@dataclass(frozen=True)
class GuitarPart:
    """Strums in order of time, and the passages with a pace of their own."""

    strums: tuple[Strum, ...]
    most_per_s: int = 6
    min_sustain_beats: float = 0.75
    mapper: FretMapper = field(default_factory=FretMapper)
    feel: StrumFeel = field(default_factory=StrumFeel)
    passages: tuple[Passage, ...] = ()
    runs: QuickRuns = field(default_factory=QuickRuns)

    _SHORT_BEATS: ClassVar[float] = 1 / 8

    def __len__(self) -> int:
        """Return how many strums there are."""
        return len(self.strums)

    @property
    def end_s(self) -> float:
        """When the last strum stops sounding."""
        return max(strum.end_s for strum in self.strums)

    def delayed(self, seconds: float) -> "GuitarPart":
        """Return the part starting later."""
        return replace(
            self,
            strums=tuple(self._moved(strum, strum.start_s + seconds) for strum in self.strums),
            passages=tuple(passage.delayed(seconds) for passage in self.passages),
        )

    def until(self, end_s: float) -> "GuitarPart":
        """Return the part without anything after a time."""
        kept = (strum for strum in self.strums if strum.start_s < end_s)
        return replace(self, strums=tuple(replace(strum, end_s=min(strum.end_s, end_s)) for strum in kept))

    def playable(self) -> "GuitarPart":
        """Return the part with its strongest strums, no more than a hand plays in any one second."""
        return replace(self, strums=self._thinned(self.strums))

    def snapped(self, tempo_map: TempoMap, grid: Grid) -> "GuitarPart":
        """Return the part on a grid, or its passages' own, keeping the stronger of strums that land together."""
        by_grid: defaultdict[Grid, list[Strum]] = defaultdict(list)
        for strum in self.strums:
            passage = self._passage(strum)
            by_grid[passage.grid if passage else grid].append(strum)
        snapped = [
            (beat, strum)
            for own_grid, strums in by_grid.items()
            for beat, strum in zip(
                own_grid.snap(tempo_map.beat_at(strum.start_s) for strum in strums), strums, strict=True
            )
        ]
        by_beat: dict[float, Strum] = {}
        for beat, strum in sorted(snapped, key=lambda placed: placed[0]):
            rival = by_beat.get(beat)
            if rival is None or strum.strength > rival.strength:
                by_beat[beat] = self._moved(strum, tempo_map.time_at(beat))
        reachable = self.runs.playable(tuple(by_beat.values()), tuple(by_beat))
        return replace(self, strums=tuple(reachable)).playable()

    def notes(self, tempo_map: TempoMap) -> list[Note]:
        """Return the part as Expert notes, each held only while it sounds and nothing follows."""
        beats = [tempo_map.beat_at(strum.start_s) for strum in self.strums]
        ends = [tempo_map.beat_at(strum.end_s) for strum in self.strums]
        frets = self.feel.charted(self.strums, beats, self.mapper.frets(self.strums, beats))
        nexts = [*beats[1:], float("inf")]
        return [
            Note(beat, DIFFICULTY_BASE_PITCH["expert"] + lane, self._length(beat, end, following))
            for beat, end, following, lanes in zip(beats, ends, nexts, frets, strict=True)
            for lane in lanes
        ]

    def lyrics(self, tempo_map: TempoMap) -> list[tuple[float, str]]:  # noqa: ARG002
        """Return no words."""
        return []

    def _length(self, beat: float, end: float, following: float) -> float:
        """Return how long a strum is held, leaving a gap before the next."""
        held = min(end, following - self._SHORT_BEATS) - beat
        return held if held >= self.min_sustain_beats else min(self._SHORT_BEATS, following - beat)

    def _passage(self, strum: Strum) -> Passage | None:
        """Return the passage a strum is in, if any."""
        return next((passage for passage in self.passages if passage.holds(strum.start_s)), None)

    @staticmethod
    def _moved(strum: Strum, start_s: float) -> Strum:
        """Return a strum at a new time, as long as it was."""
        return replace(strum, start_s=start_s, end_s=start_s + strum.end_s - strum.start_s)

    def _thinned(self, strums: Iterable[Strum]) -> tuple[Strum, ...]:
        """Return the strongest strums, no more than a hand plays in any one second."""
        kept: list[Strum] = []
        for strum in sorted(strums, key=lambda strum: -strum.strength):
            nearby = sorted(other.start_s for other in kept if abs(other.start_s - strum.start_s) < 1)
            crowds = (
                sum(start <= other < start + 1 for other in (*nearby, strum.start_s))
                for start in (*nearby, strum.start_s)
            )
            passage = self._passage(strum)
            if max(crowds) <= (passage.most_per_s if passage else self.most_per_s):
                kept.append(strum)
        return tuple(sorted(kept, key=lambda strum: strum.start_s))
