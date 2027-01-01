"""Chooses which drum hits an easier difficulty keeps."""

from collections.abc import Collection, Sequence
from dataclasses import dataclass, replace
from enum import StrEnum
from typing import ClassVar

from yarg_pipeline.charting.charted_strum import ChartedStrum


class Driver(StrEnum):
    """What drives a song, and so stays longest as its drums get easier."""

    CYMBALS = "cymbals"
    KICK = "kick"


@dataclass(frozen=True)
class DrumThinner:
    """Lays a song's hits down again, those that matter most first, each only if it fits around those there.

    Crashes come first, then what is on the beat, then the rest. Within each, the snare comes first, then toms,
    cymbals and the kick, or the kick, toms and cymbals in a song the kick drives. So what comes last is the
    first to go. Hits are together or at least `min_gap_s` apart, and no more than `most_hands` are struck by
    hand at once. Kicks are at least `min_kick_gap_s` apart, unless they drive the song.
    """

    driver: Driver
    min_gap_s: float
    min_kick_gap_s: float
    most_hands: int

    _KICK: ClassVar[int] = 0
    _SNARE: ClassVar[int] = 1
    _CRASH: ClassVar[int] = 4
    _BEATS_PER_BAR: ClassVar[int] = 4
    _ON_BEAT: ClassVar[float] = 0.05
    _SAME_TIME_S: ClassVar[float] = 0.005

    def thinned(
        self, hits: Sequence[ChartedStrum], times_s: Sequence[float], *, tom_beats: Collection[tuple[float, int]]
    ) -> list[ChartedStrum]:
        """Return the hits kept, given when each is and which of them, by beat and lane, are toms."""
        strokes = [
            (*self._rank(hit.beat, lane, is_tom=(hit.beat, lane) in tom_beats), index, lane)
            for index, hit in enumerate(hits)
            for lane in hit.lanes
        ]
        kept: dict[int, set[int]] = {}
        for *_, index, lane in sorted(strokes):
            if self._fits(index, lane, kept, times_s):
                kept.setdefault(index, set()).add(lane)
        return [replace(hits[index], lanes=tuple(sorted(kept[index]))) for index in sorted(kept)]

    def _rank(self, beat: float, lane: int, *, is_tom: bool) -> tuple[int, int, int]:
        """Return when a hit is laid down, lowest first: by whether it marks the beat, its piece, and its beat."""
        place = (beat + self._ON_BEAT) % self._BEATS_PER_BAR
        is_on_beat = place % 1 < 2 * self._ON_BEAT
        importance = {0: 0, self._BEATS_PER_BAR // 2: 1}.get(int(place), 2) if is_on_beat else 3
        if lane == self._CRASH and not is_tom:
            return 0, 0, importance
        return 1 if is_on_beat else 2, self._turn(lane, is_tom=is_tom), importance

    def _turn(self, lane: int, *, is_tom: bool) -> int:
        """Return when a piece other than a crash is laid down: 0 first."""
        if lane == self._SNARE:
            return 0
        if lane == self._KICK:
            return 1 if self.driver == Driver.KICK else 4
        return 2 if is_tom else 3

    def _fits(self, index: int, lane: int, kept: dict[int, set[int]], times_s: Sequence[float]) -> bool:
        """Return whether a hit can be played with those already kept."""
        if lane == self._KICK:
            kicks = [other for other, lanes in kept.items() if self._KICK in lanes]
            gap_s = self.min_gap_s if self.driver == Driver.KICK else self.min_kick_gap_s
            if not self._is_clear(index, kicks, times_s, gap_s):
                return False
        elif len(kept.get(index, set()) - {self._KICK}) >= self.most_hands:
            return False
        return index in kept or self._is_clear(index, kept, times_s, self.min_gap_s)

    def _is_clear(self, index: int, others: Collection[int], times_s: Sequence[float], gap_s: float) -> bool:
        """Return whether a hit has enough time before and after it."""
        return all(abs(times_s[index] - times_s[other]) >= gap_s - self._SAME_TIME_S for other in others)
