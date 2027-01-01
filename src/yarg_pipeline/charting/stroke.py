"""One stroke on a snare or tom."""

from dataclasses import dataclass


@dataclass(frozen=True, order=True)
class Stroke:
    """When a drum is struck, how hard from 0 to 1, and the pitch it rings at. A snare has none."""

    time_s: float
    strength: float
    pitch_hz: float | None = None
