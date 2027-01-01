"""Converts between seconds and beats through a project's tempo changes."""

from bisect import bisect_right
from collections.abc import Sequence
from dataclasses import dataclass
from functools import cached_property


@dataclass(frozen=True)
class TempoPoint:
    """A tempo that holds from one moment until the next point."""

    time_s: float
    bpm: float


@dataclass(frozen=True)
class TempoMap:
    """Every tempo in a project, the first at 0 seconds."""

    points: tuple[TempoPoint, ...]

    @property
    def is_steady(self) -> bool:
        """Whether the project keeps one tempo throughout."""
        return len({point.bpm for point in self.points}) == 1

    def beat_at(self, time_s: float) -> float:
        """Return the beat playing at a time."""
        index = self._last_at_or_before([point.time_s for point in self.points], time_s)
        point = self.points[index]
        return self._point_beats[index] + (time_s - point.time_s) * point.bpm / 60

    def time_at(self, beat: float) -> float:
        """Return the time in seconds a beat plays at."""
        index = self._last_at_or_before(self._point_beats, beat)
        point = self.points[index]
        return point.time_s + (beat - self._point_beats[index]) * 60 / point.bpm

    @cached_property
    def _point_beats(self) -> list[float]:
        """The beat each point falls on."""
        beats = [0.0]
        for point, following in zip(self.points, self.points[1:], strict=False):
            beats.append(beats[-1] + (following.time_s - point.time_s) * point.bpm / 60)
        return beats

    @staticmethod
    def _last_at_or_before(starts: Sequence[float], position: float) -> int:
        """Return the index of the span a position falls in."""
        return max(0, bisect_right(starts, position) - 1)
