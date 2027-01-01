"""A stretch of a song played at a pace of its own."""

from dataclasses import dataclass, replace

from yarg_pipeline.charting.grid import Grid


@dataclass(frozen=True)
class Passage:
    """From when to when it is, the most strums a second in it, and the grid they snap to."""

    start_s: float
    end_s: float
    most_per_s: int
    grid: Grid

    def holds(self, time_s: float) -> bool:
        """Return whether a time is within the passage."""
        return self.start_s <= time_s < self.end_s

    def delayed(self, seconds: float) -> "Passage":
        """Return the passage starting later."""
        return replace(self, start_s=self.start_s + seconds, end_s=self.end_s + seconds)
