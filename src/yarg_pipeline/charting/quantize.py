"""Snaps beats to a musical grid."""

from collections import defaultdict
from collections.abc import Iterable, Sequence

import numpy as np

# A finer grid always fits closer, so each division must earn its place by this much, in beats.
_FINENESS_COST = 0.004
# How early a hit may be and still belong to the beat after it.
_EARLY_BEATS = 1 / 12


def snap(beats: Iterable[float], divisions: Sequence[int]) -> list[float]:
    """Snap each beat to one of the divisions of a beat, whichever suits the hits around it."""
    positions = list(beats)
    by_beat: defaultdict[int, list[float]] = defaultdict(list)
    for position in positions:
        by_beat[_owning_beat(position)].append(position)
    division = {beat: _best_division(group, divisions) for beat, group in by_beat.items()}
    return [_nearest(position, division[_owning_beat(position)]) for position in positions]


def _owning_beat(position: float) -> int:
    """Return the beat a position belongs to."""
    return int(np.floor(position + _EARLY_BEATS))


def _nearest(position: float, division: int) -> float:
    """Return the closest point on a grid."""
    return round(position * division) / division


def _best_division(positions: Sequence[float], divisions: Sequence[int]) -> int:
    """Return the division that fits one beat's hits with the least cost."""

    def cost(division: int) -> float:
        error = sum(abs(p * division - round(p * division)) / division for p in positions)
        return error / len(positions) + division * _FINENESS_COST

    return min(divisions, key=cost)
