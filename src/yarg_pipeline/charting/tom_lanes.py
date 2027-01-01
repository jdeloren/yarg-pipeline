"""Gives each tom in a kit a lane of its own."""

from collections.abc import Sequence
from itertools import combinations, pairwise

import numpy as np
from numpy.typing import NDArray


class TomLanes:
    """Tells a kit's toms apart by pitch, as many as there are lanes, each in the same lane throughout the song."""

    # Toms tuned closer than this ratio are one tom.
    _ONE_TOM_RATIO = 1.15

    def __init__(self, lanes: Sequence[int]) -> None:
        """Take the lanes toms may use, from the lowest tom up. A lone tom gets the middle one."""
        self._lanes = lanes

    def for_pitches(self, pitches_hz: Sequence[float]) -> list[int]:
        """Return the lane of each hit, given its pitch."""
        if not pitches_hz:
            return []
        heights = np.log(pitches_hz)
        distinct = np.unique(heights.round(2))
        for count in range(min(len(self._lanes), len(distinct)), 1, -1):
            edges = self._edges(heights, distinct, count)
            toms = np.searchsorted(edges, heights)
            centers = [float(np.median(heights[toms == tom])) for tom in range(count)]
            if all(above - below >= np.log(self._ONE_TOM_RATIO) for below, above in pairwise(centers)):
                return [self._lanes[int(tom)] for tom in toms]
        return [self._lanes[len(self._lanes) // 2]] * len(heights)

    def _edges(self, heights: NDArray[np.float64], distinct: NDArray[np.float64], count: int) -> tuple[float, ...]:
        """Return the heights that part the hits into the tightest groups."""
        between = [float(below + above) / 2 for below, above in pairwise(distinct)]
        return min(combinations(between, count - 1), key=lambda edges: self._spread(heights, edges))

    @staticmethod
    def _spread(heights: NDArray[np.float64], edges: tuple[float, ...]) -> float:
        """Return how far hits lie from the middle of their group, in all."""
        toms = np.searchsorted(edges, heights)
        groups = [heights[toms == tom] for tom in range(len(edges) + 1)]
        return float(sum(np.abs(group - np.median(group)).sum() for group in groups if len(group)))
