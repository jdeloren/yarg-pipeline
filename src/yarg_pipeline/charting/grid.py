"""The musical grid notes snap to."""

from collections import defaultdict
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from typing import ClassVar

import numpy as np


@dataclass(frozen=True)
class Grid:
    """The parts of a beat that notes may fall on, as divisions: 3 for triplets, 4 for sixteenths."""

    divisions: tuple[int, ...]

    # A finer division always fits closer, so each must earn its place by this much, in beats.
    _FINENESS_COST: ClassVar[float] = 0.004
    # How early a hit may be and still belong to the beat after it.
    _EARLY_BEATS: ClassVar[float] = 1 / 12

    def snap(self, beats: Iterable[float]) -> list[float]:
        """Move each position to one of the divisions of its beat, whichever suits the hits around it."""
        positions = list(beats)
        by_beat: defaultdict[int, list[float]] = defaultdict(list)
        for position in positions:
            by_beat[self._owning_beat(position)].append(position)
        division = {beat: self._best_division(group) for beat, group in by_beat.items()}
        return [self._nearest(position, division[self._owning_beat(position)]) for position in positions]

    def _owning_beat(self, position: float) -> int:
        """Return the beat a position belongs to."""
        return int(np.floor(position + self._EARLY_BEATS))

    def _best_division(self, positions: Sequence[float]) -> int:
        """Return the division that fits one beat's hits with the least cost."""
        return min(self.divisions, key=lambda division: self._cost(positions, division))

    def _cost(self, positions: Sequence[float], division: int) -> float:
        """Return how far a division moves the hits on average, plus the cost of its fineness."""
        moved = sum(abs(position * division - round(position * division)) / division for position in positions)
        return moved / len(positions) + division * self._FINENESS_COST

    @staticmethod
    def _nearest(position: float, division: int) -> float:
        """Return the closest point a division allows."""
        return round(position * division) / division
