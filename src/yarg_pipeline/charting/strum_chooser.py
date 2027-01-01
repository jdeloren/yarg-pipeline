"""Chooses which strums an easier difficulty keeps."""

from collections.abc import Sequence
from dataclasses import dataclass
from enum import StrEnum
from typing import ClassVar

import numpy as np

from yarg_pipeline.charting.charted_strum import ChartedStrum


class KeptStrums(StrEnum):
    """Which strums matter most when some must go."""

    STEADY = "steady"
    RHYTHM = "rhythm"


@dataclass(frozen=True)
class StrumChooser:
    """Keeps the strums that matter most, throughout a song, with time between them to play each.

    `steady` keeps those on the beat, so an easier part is the song's pulse. `rhythm` keeps those that start
    a phrase or a new chord, or ring on, so an easier part is an outline of the strumming itself.
    Kept strums are at least `min_gap_s` apart, or `min_change_gap_s` where the hand must change shape,
    not only add or lift a finger, and a finger goes `min_move_lanes` or more.
    """

    kept: KeptStrums
    min_gap_s: float
    min_change_gap_s: float
    min_move_lanes: int = 1

    _BEATS_PER_BAR: ClassVar[int] = 4
    _ON_BEAT: ClassVar[float] = 0.05
    _REST_S: ClassVar[float] = 0.6
    _HELD_BEATS: ClassVar[float] = 0.7
    _SAME_TIME_S: ClassVar[float] = 0.005
    # What a strum is worth, and what being each of these adds: first in the bar, on beat 3, on any beat, the
    # start of a phrase, a new shape, held.
    _WORTH: ClassVar[dict[KeptStrums, tuple[float, ...]]] = {
        KeptStrums.STEADY: (0.4, 0.8, 0.4, 0.6, 0.2, 0.1, 0.1),
        KeptStrums.RHYTHM: (0.15, 0.2, 0.1, 0.4, 0.8, 0.8, 0.4),
    }

    def chosen(self, strums: Sequence[ChartedStrum], times_s: Sequence[float]) -> list[int]:
        """Return the indexes of the strums to keep: of all ways to keep enough time between, the one worth most."""
        worths = self._worths(strums, times_s)
        best: list[float] = []
        came_from: list[int | None] = []
        for index, worth in enumerate(worths):
            ways = [
                (best[before], before)
                for before in range(index)
                if self._has_time(strums[before], strums[index], times_s[index] - times_s[before])
            ]
            total, before = max(ways, key=lambda way: way[0], default=(0.0, None))
            best.append(total + worth)
            came_from.append(before)
        kept: list[int] = []
        last = int(np.argmax(best)) if best else None
        while last is not None:
            kept.append(last)
            last = came_from[last]
        return kept[::-1]

    def _has_time(self, before: ChartedStrum, after: ChartedStrum, gap_s: float) -> bool:
        """Return whether there is time to play one strum after another."""
        needed_s = self.min_change_gap_s if self._is_move(before, after) else self.min_gap_s
        return gap_s >= needed_s - self._SAME_TIME_S

    def _is_move(self, before: ChartedStrum, after: ChartedStrum) -> bool:
        """Return whether the hand needs the longer time to get from one strum to another."""
        held, wanted = set(before.lanes), set(after.lanes)
        if held <= wanted or wanted <= held:
            return False
        reach = max(min(abs(lane - other) for other in held) for lane in wanted - held)
        return reach >= self.min_move_lanes

    def _worths(self, strums: Sequence[ChartedStrum], times_s: Sequence[float]) -> list[float]:
        """Return how much each strum matters."""
        worths = []
        for index, strum in enumerate(strums):
            place = (strum.beat + self._ON_BEAT) % self._BEATS_PER_BAR
            is_on_beat = place % 1 < 2 * self._ON_BEAT
            is_first = index == 0
            traits = (
                True,
                is_on_beat and int(place) == 0,
                is_on_beat and int(place) == self._BEATS_PER_BAR // 2,
                is_on_beat,
                is_first or times_s[index] - times_s[index - 1] > self._REST_S,
                is_first or strum.lanes != strums[index - 1].lanes,
                strum.length_beats >= self._HELD_BEATS,
            )
            worths.append(sum(worth for worth, has in zip(self._WORTH[self.kept], traits, strict=True) if has))
        return worths
