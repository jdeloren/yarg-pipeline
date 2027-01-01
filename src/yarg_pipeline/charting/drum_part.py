"""A drum part: the hits a drummer plays, and the notes that chart them."""

from collections.abc import Iterator, Sequence
from dataclasses import dataclass, replace
from typing import ClassVar

from yarg_pipeline.charting.grid import Grid
from yarg_pipeline.midi import Note, without_overlaps
from yarg_pipeline.reaper.tempo_map import TempoMap

KICK, RED, YELLOW, BLUE, GREEN = 96, 97, 98, 99, 100
# In pro drums a lane is a cymbal unless its marker covers the note.
TOM_MARKER = {YELLOW: 110, BLUE: 111, GREEN: 112}


@dataclass(frozen=True, order=True)
class DrumHit:
    """One drum or cymbal struck, with its strength from 0 to 1."""

    time_s: float
    lane: int
    is_tom: bool = False
    strength: float = 1.0


@dataclass(frozen=True)
class DrumPart:
    """Drum hits in order of time."""

    hits: tuple[DrumHit, ...]
    fastest_cymbals_s: float = 0

    _HANDS: ClassVar[int] = 2
    _TOGETHER_S: ClassVar[float] = 0.03

    def __len__(self) -> int:
        """Return how many hits there are."""
        return len(self.hits)

    @property
    def end_s(self) -> float:
        """When the last hit falls."""
        return self.hits[-1].time_s

    def delayed(self, seconds: float) -> "DrumPart":
        """Return the part starting later."""
        return replace(self, hits=tuple(replace(hit, time_s=hit.time_s + seconds) for hit in self.hits))

    def until(self, end_s: float) -> "DrumPart":
        """Return the part without anything after a time."""
        return replace(self, hits=tuple(hit for hit in self.hits if hit.time_s < end_s))

    def playable(self) -> "DrumPart":
        """Return the part with hits struck together lined up: one per lane, and the strongest two for the hands.

        Cymbals too close to another are left out.
        """
        reached = [hit for group in self._struck_together() for hit in self._within_reach(group)]
        return replace(self, hits=tuple(sorted(self._without_crowded_cymbals(reached))))

    def snapped(self, tempo_map: TempoMap, grid: Grid) -> "DrumPart":
        """Return the part on a grid, still playable where that brings separate hits together."""
        beats = grid.snap(tempo_map.beat_at(hit.time_s) for hit in self.hits)
        moved = (replace(hit, time_s=tempo_map.time_at(beat)) for hit, beat in zip(self.hits, beats, strict=True))
        return replace(self, hits=tuple(moved)).playable()

    def notes(self, tempo_map: TempoMap) -> list[Note]:
        """Return the part as notes, with a marker over each tom."""
        placed = set()
        for hit in self.hits:
            beat = tempo_map.beat_at(hit.time_s)
            placed.add((beat, hit.lane))
            if hit.is_tom:
                placed.add((beat, TOM_MARKER[hit.lane]))
        return without_overlaps(Note(beat, pitch) for beat, pitch in placed)

    def lyrics(self, tempo_map: TempoMap) -> list[tuple[float, str]]:  # noqa: ARG002
        """Return no words."""
        return []

    def _without_crowded_cymbals(self, hits: Sequence[DrumHit]) -> list[DrumHit]:
        """Return the hits with one of each run of crowded cymbals: with a drum if it can be, or the strongest."""
        cymbals = [hit for hit in hits if hit.lane not in {KICK, RED} and not hit.is_tom]
        drums = [hit for hit in hits if hit not in cymbals]
        drum_times = {hit.time_s for hit in drums}
        kept: list[DrumHit] = []
        for cymbal in sorted(cymbals, key=lambda hit: (hit.time_s not in drum_times, -hit.strength)):
            if not any(0 < abs(cymbal.time_s - other.time_s) < self.fastest_cymbals_s for other in kept):
                kept.append(cymbal)
        return drums + kept

    def _struck_together(self) -> Iterator[list[DrumHit]]:
        """Yield runs of hits too close in time to be played apart."""
        group: list[DrumHit] = []
        for hit in sorted(self.hits):
            if group and hit.time_s - group[0].time_s > self._TOGETHER_S:
                yield group
                group = []
            group.append(hit)
        if group:
            yield group

    def _within_reach(self, group: Sequence[DrumHit]) -> list[DrumHit]:
        """Return what one drummer can strike at once, all at the strongest hit's time."""
        time_s = max(group, key=lambda hit: hit.strength).time_s
        by_lane: dict[int, DrumHit] = {}
        for hit in sorted(group, key=lambda hit: -hit.strength):
            by_lane.setdefault(hit.lane, hit)
        feet = [hit for hit in by_lane.values() if hit.lane == KICK]
        hands = [hit for hit in by_lane.values() if hit.lane != KICK][: self._HANDS]
        return [replace(hit, time_s=time_s) for hit in feet + hands]
