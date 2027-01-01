"""Moves strums onto the fewer lanes of an easier difficulty."""

from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass, replace
from itertools import combinations, pairwise
from typing import ClassVar

from yarg_pipeline.charting.charted_strum import ChartedStrum
from yarg_pipeline.midi import LANES_PER_DIFFICULTY

Lanes = tuple[int, ...]


@dataclass(frozen=True)
class LaneSqueezer:
    """Gives each shape in a song one easier shape, the same each time it is played.

    A shape that already fits is kept. The rest are chosen together, so that each stays near where it was
    and the hand still moves, and moves the right way, from one to the next.
    """

    lanes: int
    most_notes: int

    _COLLAPSED_COST: ClassVar[float] = 1.0
    _WRONG_WAY_COST: ClassVar[float] = 1.5
    _ROUNDS: ClassVar[int] = 10

    def squeezed(self, strums: Sequence[ChartedStrum]) -> list[ChartedStrum]:
        """Return the strums on the lanes allowed."""
        counts = Counter(strum.lanes for strum in strums)
        moves = Counter((before.lanes, after.lanes) for before, after in pairwise(strums) if before != after)
        choices = {shape: self._choices(shape) for shape in counts}
        easier = {shape: min(ways, key=lambda way: self._distance(shape, way)) for shape, ways in choices.items()}
        for _ in range(self._ROUNDS):
            before = dict(easier)
            for shape, count in counts.most_common():
                costs = {
                    way: count * self._distance(shape, way) + self._moves_cost(moves, easier | {shape: way})
                    for way in choices[shape]
                }
                easier[shape] = min(costs, key=costs.__getitem__)
            if easier == before:
                break
        return [replace(strum, lanes=easier[strum.lanes]) for strum in strums]

    def _choices(self, shape: Lanes) -> list[Lanes]:
        """Return the shapes that may stand for a shape: itself alone if it fits."""
        if shape[-1] < self.lanes and len(shape) <= self.most_notes:
            return [shape]
        return list(combinations(range(self.lanes), min(len(shape), self.most_notes)))

    def _distance(self, shape: Lanes, way: Lanes) -> float:
        """Return how far a shape moves. A chord that loses notes is spread over the lanes left."""
        if len(way) == len(shape):
            return float(sum(abs(old - new) for old, new in zip(shape, way, strict=True)))
        scale = (self.lanes - 1) / (LANES_PER_DIFFICULTY - 1)
        return abs(self._height(shape) * scale - self._height(way))

    def _moves_cost(self, moves: Counter[tuple[Lanes, Lanes]], easier: dict[Lanes, Lanes]) -> float:
        """Return the cost of what becomes of every move in the song."""
        return sum(
            times * self._move_cost(before, after, easier[before], easier[after])
            for (before, after), times in moves.items()
        )

    def _move_cost(self, before: Lanes, after: Lanes, new_before: Lanes, new_after: Lanes) -> float:
        """Return the cost of a move that no longer moves, or moves the wrong way."""
        climb = self._height(after) - self._height(before)
        new_climb = self._height(new_after) - self._height(new_before)
        if climb * new_climb < 0:
            return self._WRONG_WAY_COST
        return self._COLLAPSED_COST if climb and not new_climb else 0.0

    @staticmethod
    def _height(shape: Lanes) -> float:
        """Return where the hand is on the neck."""
        return sum(shape) / len(shape)
