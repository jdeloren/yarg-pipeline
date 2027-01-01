"""Gives each chord of a song one shape on the lanes."""

from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from itertools import groupby, pairwise
from typing import ClassVar

from yarg_pipeline.transcription.chord import OCTAVE, Chord
from yarg_pipeline.transcription.strum import FIFTH, MAJOR_THIRD, MINOR_THIRD

Places = dict[Chord, int]
Changes = Counter[tuple[Chord, Chord]]


@dataclass(frozen=True)
class ChordShapes:
    """Places chords so that changes look like the hand's own: up the lanes for a higher chord, and not far.

    A power chord is two lanes side by side, and a full major or minor chord is three. Any other is two
    with one between, so each but the power chord can sit in three places.
    """

    lanes: int = 5
    same_place_cost: float = 5.0
    wrong_way_cost: float = 2.0
    distance_cost: float = 0.5
    range_cost: float = 0.5

    _LEAST_GAIN: ClassVar[float] = 1e-9
    _LONGEST_COUNTED: ClassVar[int] = 8

    def frets(self, chords: Sequence[Chord]) -> dict[Chord, tuple[int, ...]]:
        """Return the lanes for each chord, given the chord of every strum in the order they are played."""
        changes = self._changes(chords)
        suited = self._suited(Counter(chords))
        places = {chord: round(place) for chord, place in suited.items()}
        cost = self._cost(places, changes, suited)
        while better := self._improved(places, cost, changes, suited):
            places, cost = better
        return {chord: tuple(place + step for step in self.shape(chord)) for chord, place in places.items()}

    @staticmethod
    def shape(chord: Chord) -> tuple[int, ...]:
        """Return a chord's lanes, as steps above its lowest."""
        above = {interval % OCTAVE for interval in chord.intervals} - {0}
        if above == {FIFTH}:
            return (0, 1)
        return (0, 1, 2) if above in ({MINOR_THIRD, FIFTH}, {MAJOR_THIRD, FIFTH}) else (0, 2)

    def _changes(self, chords: Sequence[Chord]) -> Changes:
        """Weigh each change of chord by how long its shorter chord lasts, as a long one sets what is heard.

        A change is heard also across one passing strum.
        """
        runs = [(chord, len(list(strums))) for chord, strums in groupby(chords)]
        across = [
            (before, after)
            for before, (_, passing), after in zip(runs, runs[1:], runs[2:], strict=False)
            if passing == 1
        ]
        changes: Changes = Counter()
        for (before, before_length), (after, after_length) in [*pairwise(runs), *across]:
            if before != after:
                changes[before, after] += min(before_length, after_length, self._LONGEST_COUNTED)
        return changes

    def _highest_place(self, chord: Chord) -> int:
        """Return the highest lane a chord's shape can start on."""
        return self.lanes - 1 - self.shape(chord)[-1]

    def _suited(self, strums: Counter[Chord]) -> dict[Chord, float]:
        """Return the place each root suits, so that the song's strums spread evenly over the places."""
        suited = {}
        below = 0
        for chord in sorted(strums, key=lambda chord: (chord.root, chord.intervals)):
            suited[chord] = (below + strums[chord] / 2) / strums.total() * self._highest_place(chord)
            below += strums[chord]
        return suited

    def _improved(
        self, places: Places, cost: float, changes: Changes, suited: Mapping[Chord, float]
    ) -> tuple[Places, float] | None:
        """Return the best places that differ by one chord, or by two that follow each other, if any are better."""
        singles = [{chord: place} for chord in places for place in range(self._highest_place(chord) + 1)]
        pairs = [
            {before: first, after: second}
            for before, after in changes
            for first in range(self._highest_place(before) + 1)
            for second in range(self._highest_place(after) + 1)
        ]
        options = ({**places, **moved} for moved in (*singles, *pairs))
        best = min(options, key=lambda option: self._cost(option, changes, suited), default=places)
        best_cost = self._cost(best, changes, suited)
        return (best, best_cost) if best_cost < cost - self._LEAST_GAIN else None

    def _cost(self, places: Places, changes: Changes, suited: Mapping[Chord, float]) -> float:
        """Return the cost of every change of chord, and of each chord's distance from where its root suits."""
        moves = sum(count * self._change_cost(before, after, places) for (before, after), count in changes.items())
        played = Counter(chord for change, count in changes.items() for chord in change * count)
        return moves + self.range_cost * sum(played[chord] * abs(places[chord] - suited[chord]) for chord in places)

    def _change_cost(self, before: Chord, after: Chord, places: Places) -> float:
        """Return the cost of one change of chord."""
        moved = places[after] - places[before]
        climb = after.root - before.root
        cost = self.distance_cost * abs(moved)
        if moved == 0 and self.shape(before) == self.shape(after):
            cost += self.same_place_cost
        if moved * climb < 0:
            cost += self.wrong_way_cost
        return cost
