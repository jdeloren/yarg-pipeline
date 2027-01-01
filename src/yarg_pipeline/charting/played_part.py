"""What a finished part plays, for planning energy on top of it."""

from bisect import bisect_left
from collections.abc import Mapping
from dataclasses import dataclass
from functools import cached_property
from itertools import pairwise
from typing import ClassVar

from yarg_pipeline.charting.energy_plan import Span
from yarg_pipeline.errors import PipelineError


@dataclass(frozen=True)
class PlayedPart:
    """The beats each difficulty of a part has notes on, in order, the hardest first, and how long those last.

    A sung part has `sung_phrases`, and its energy must cover one of them exactly.
    """

    track: str
    beats: Mapping[str, tuple[float, ...]]
    lengths: tuple[float, ...]
    sung_phrases: tuple[Span, ...] = ()

    _SAME_BEATS: ClassVar[float] = 1 / 100

    def __post_init__(self) -> None:
        """Refuse a part with a difficulty missing, as energy must be there to earn in all of them."""
        if empty := [name for name, beats in self.beats.items() if not beats]:
            raise PipelineError(f"{self.track} has no {empty[0]} notes; finish every difficulty before its energy")

    @property
    def hardest(self) -> tuple[float, ...]:
        """The beats of the hardest difficulty."""
        return next(iter(self.beats.values()))

    def count(self, span: Span) -> int:
        """Return on how many beats the hardest difficulty has notes within a span."""
        return self._count(self.hardest, span)

    def is_played(self, span: Span) -> bool:
        """Return whether every difficulty has a note within a span."""
        return all(self._count(beats, span) for beats in self.beats.values())

    def starts_with(self, span: Span, within_beats: float) -> bool:
        """Return whether the hardest difficulty has a note soon after a span starts."""
        return self._count(self.hardest, Span(span.start, span.start + within_beats)) > 0

    def busyness(self, span: Span) -> float:
        """Return how densely a span is played, as a share of the whole part."""
        usual = len(self.hardest) / max(1, self.hardest[-1] - self.hardest[0])
        return self.count(span) / span.length / usual

    def longest_note(self, span: Span) -> float:
        """Return how long the longest note starting within a span is held, or 0 where there is none."""
        first, last = bisect_left(self.hardest, span.start), bisect_left(self.hardest, span.end)
        return max(self.lengths[first:last], default=0)

    def pause_before(self, beat: float) -> float:
        """Return how long a pause ends at the next note from a beat, as the share of gaps in the part it beats."""
        index = bisect_left(self.hardest, beat)
        if index in (0, len(self.hardest)):
            return 1
        return bisect_left(self._gaps, self.hardest[index] - self.hardest[index - 1] - self._SAME_BEATS) / len(
            self._gaps
        )

    @cached_property
    def _gaps(self) -> list[float]:
        """The time from each note to the next, the shortest first."""
        return sorted(after - before for before, after in pairwise(self.hardest))

    @staticmethod
    def _count(beats: tuple[float, ...], span: Span) -> int:
        """Return how many beats fall within a span."""
        return bisect_left(beats, span.end) - bisect_left(beats, span.start)
