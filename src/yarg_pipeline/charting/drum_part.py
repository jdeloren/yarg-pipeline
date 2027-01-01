"""A drum part: the hits a drummer plays, and the notes that chart them."""

from collections.abc import Iterator, Sequence
from dataclasses import dataclass, replace
from typing import ClassVar

from yarg_pipeline.charting.quantize import snap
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
        return DrumPart(tuple(replace(hit, time_s=hit.time_s + seconds) for hit in self.hits))

    def playable(self) -> "DrumPart":
        """Return the part with hits struck together lined up: one per lane, and the strongest two for the hands."""
        return DrumPart(tuple(sorted(hit for group in self._struck_together() for hit in self._within_reach(group))))

    def snapped(self, tempo_map: TempoMap, divisions: Sequence[int]) -> "DrumPart":
        """Return the part on the grid, still playable where that brings separate hits together."""
        beats = snap([tempo_map.beat_at(hit.time_s) for hit in self.hits], divisions)
        moved = (replace(hit, time_s=tempo_map.time_at(beat)) for hit, beat in zip(self.hits, beats, strict=True))
        return DrumPart(tuple(moved)).playable()

    def notes(self, tempo_map: TempoMap) -> list[Note]:
        """Return the part as notes, with a marker over each tom."""
        placed = set()
        for hit in self.hits:
            beat = tempo_map.beat_at(hit.time_s)
            placed.add((beat, hit.lane))
            if hit.is_tom:
                placed.add((beat, TOM_MARKER[hit.lane]))
        return without_overlaps(Note(beat, pitch) for beat, pitch in placed)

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
