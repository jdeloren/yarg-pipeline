"""Chooses frets for pitches: what a hand does on five lanes to follow what it does on a neck."""

from collections.abc import Sequence
from dataclasses import dataclass, field

import numpy as np
from numpy.typing import NDArray

from yarg_pipeline.charting.chord_shapes import ChordShapes
from yarg_pipeline.charting.riff_finder import RiffFinder
from yarg_pipeline.transcription.chord import OCTAVE
from yarg_pipeline.transcription.strum import FIFTH, Strum


@dataclass(frozen=True)
class FretMapper:
    """Maps strums to lanes, 0 for green to 4 for orange.

    Frets rise and fall with the pitch, and a repeated pitch keeps its fret. Each strum is also drawn to
    where its pitch sits in the range of the music around it, so a part that climbs the neck moves the
    hand with it, and a riff that returns is drawn to the frets it had the first time. Of all ways
    through, the cheapest is chosen. A strum that is part of a chord gets that chord's one shape.
    """

    lanes: int = 5
    window_beats: float = 16
    smallest_range: int = 12
    anchor_cost: float = 0.35
    repeat_cost: float = 3.0
    wrong_way_cost: float = 1.5
    fast_beats: float = 0.5
    fast_chord_cost: float = 0.5
    rest_beats: float = 4
    rest_share: float = 0.2
    riff_cost: float = 4.0
    riffs: RiffFinder = field(default_factory=RiffFinder)
    chords: ChordShapes = field(default_factory=ChordShapes)

    def frets(self, strums: Sequence[Strum], beats: Sequence[float]) -> list[tuple[int, ...]]:
        """Return the lanes each strum is fretted on, lowest first."""
        if not strums:
            return []
        by_chord = self.chords.frets([strum.chord for strum in strums if strum.chord])
        held = [by_chord[strum.chord] if strum.chord else None for strum in strums]
        shapes = [
            tuple(lane - lanes[0] for lane in lanes) if lanes else self.shape(strum)
            for strum, lanes in zip(strums, held, strict=True)
        ]
        anchors = self._anchors(strums, np.asarray(beats))
        place_costs = [self._place_costs(shape, anchor) for shape, anchor in zip(shapes, anchors, strict=True)]
        for costs, lanes in zip(place_costs, held, strict=True):
            if lanes:
                costs[np.arange(self.lanes) != lanes[0]] = np.inf
        first = self._cheapest_places(strums, beats, place_costs)
        for index, twin in self.riffs.first_times(strums, beats).items():
            place_costs[index] = place_costs[index] + self.riff_cost * np.abs(np.arange(self.lanes) - first[twin])
        places = self._cheapest_places(strums, beats, place_costs)
        return [tuple(place + step for step in shape) for place, shape in zip(places, shapes, strict=True)]

    def _cheapest_places(
        self, strums: Sequence[Strum], beats: Sequence[float], place_costs: Sequence[NDArray[np.float64]]
    ) -> list[int]:
        """Return the lowest lane of each strum along the cheapest way through them all."""
        costs = place_costs[0]
        came_from = []
        for index in range(1, len(strums)):
            gap = beats[index] - beats[index - 1]
            move = self._move_costs(strums[index - 1], strums[index], gap) + costs[:, None]
            came_from.append(move.argmin(0))
            costs = move.min(0) + place_costs[index]
        place = int(costs.argmin())
        places = [place]
        for previous in reversed(came_from):
            place = int(previous[place])
            places.append(place)
        return places[::-1]

    @staticmethod
    def shape(strum: Strum) -> tuple[int, ...]:
        """Return how a strum is fretted, as steps above its lowest lane. An octave is not a new note."""
        above = sorted({(pitch - strum.root) % OCTAVE for pitch in strum.pitches} - {0})
        if not above:
            return (0,)
        if len(above) == 1:
            return (0, 1) if above[0] <= FIFTH else (0, 2)
        return (0, 1, 2)

    def _anchors(self, strums: Sequence[Strum], beats: NDArray[np.float64]) -> list[float]:
        """Return the lane each strum's pitch suits, within the range played around it."""
        roots = np.array([strum.root for strum in strums])
        anchors = []
        for root, beat in zip(roots, beats, strict=True):
            low, high = np.percentile(roots[np.abs(beats - beat) <= self.window_beats], [10, 90])
            spare = max(0.0, self.smallest_range - (high - low)) / 2
            share = (root - low + spare) / (high - low + 2 * spare)
            anchors.append(float(np.clip(share, 0, 1)) * (self.lanes - 1))
        return anchors

    def _place_costs(self, shape: tuple[int, ...], anchor: float) -> NDArray[np.float64]:
        """Return the cost of each lane as a shape's lowest, refusing those where it does not fit."""
        places = np.arange(self.lanes)
        costs: NDArray[np.float64] = self.anchor_cost * np.abs(places + shape[-1] / 2 - anchor)
        return np.where(places + shape[-1] < self.lanes, costs, np.inf)

    def _move_costs(self, before: Strum, after: Strum, gap_beats: float) -> NDArray[np.float64]:
        """Return the cost of moving from each lane to each other, given how the pitch moves."""
        places = np.arange(self.lanes)
        moved = places[None, :] - places[:, None]
        climb = after.root - before.root
        if climb == 0:
            costs = self.repeat_cost * np.abs(moved)
        else:
            direction = 1 if climb > 0 else -1
            wanted = direction * min(self.lanes - 2, 1 + (abs(climb) - 1) // 3)
            costs = np.abs(moved - wanted) + self.wrong_way_cost * (moved * direction <= 0)
        if gap_beats < self.fast_beats and min(len(self.shape(before)), len(self.shape(after))) > 1:
            costs = costs + self.fast_chord_cost * np.abs(moved)
        result: NDArray[np.float64] = costs * (self.rest_share if gap_beats >= self.rest_beats else 1.0)
        return result
