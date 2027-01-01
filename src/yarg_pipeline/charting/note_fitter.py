"""Moves hand-placed notes onto a song's beat, where its sound says they belong."""

from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from numpy.typing import NDArray

from yarg_pipeline.audio.onsets import ENVELOPE_RATE, onset_envelope
from yarg_pipeline.audio.tempo_finder import SteadyTempo
from yarg_pipeline.charting.grid import Grid


@dataclass(frozen=True)
class FittedNote:
    """Where a note was and is now, in song time, and how loud an attack it landed on.

    An attack of 1 is as loud as the music around it is on average.
    """

    before_s: float
    after_s: float
    attack: float


class NoteFitter:
    """Fits the notes of a part to the attacks in its stem.

    The part is first moved as a whole. Then each note takes a place on the grid, so that together they
    stay in order, move little, move alike when they are close together, and land on attacks.
    """

    _LOCAL_S = 8
    _LOUDEST_PERCENTILE = 99
    _MOST_ATTACK = 6.0
    _SHIFTS_S = np.arange(-0.35, 0.4, 0.005)
    _REACH_S = 0.24
    # A move this far, or this unlike the move before, costs as much as half an average attack gains.
    _MOVE_S = 0.05
    _UNLIKE_S = 0.04
    _CLOSE_S = 1.0
    _OUT_OF_ORDER_COST = 1e4
    # A place only a finer division has must earn its use, by this many average attacks.
    _FINER_COST = 4.0

    def __init__(self, stem: Path, tempo: SteadyTempo, grid: Grid) -> None:
        """Listen to the stem, and lay the grid over the whole song."""
        envelope = onset_envelope(stem)
        envelope = np.minimum(envelope, np.percentile(envelope, self._LOUDEST_PERCENTILE))
        size = min(len(envelope), self._LOCAL_S * ENVELOPE_RATE)
        around = np.convolve(envelope, np.ones(size) / size, "same")
        self._attacks = np.minimum(envelope / np.maximum(around, 1e-3), self._MOST_ATTACK)
        beat_s = 60 / tempo.bpm
        beats = np.arange(-1, len(envelope) / ENVELOPE_RATE / beat_s)
        parts = np.array(sorted({step / division for division in grid.divisions for step in range(division)}))
        is_finer = [not (part * min(grid.divisions)).is_integer() for part in parts.round(9)]
        self._places_s = tempo.first_beat_s + (beats[:, None] + parts).ravel() * beat_s
        self._finer_costs = np.tile(np.array(is_finer) * self._FINER_COST, len(beats))

    def fit(self, times_s: Sequence[float]) -> list[FittedNote]:
        """Return each note's place, for the times at which a part's notes start, in order."""
        if not len(times_s):
            return []
        before = np.asarray(times_s, dtype=float)
        wanted = before + self._shift_s(before)
        places = self._path(wanted)
        return [
            FittedNote(float(was), float(self._places_s[place]), float(self._attack_at(self._places_s[place])))
            for was, place in zip(before, places, strict=True)
        ]

    def _shift_s(self, times_s: NDArray[np.float64]) -> float:
        """Return the one move that lands the whole part on the most attacks."""
        landed = [self._attack_at(times_s + shift).mean() for shift in self._SHIFTS_S]
        return float(self._SHIFTS_S[int(np.argmax(landed))])

    def _attack_at(self, times_s: NDArray[np.float64]) -> NDArray[np.float64]:
        """Return the loudest attack within 10 ms of each time."""
        frames = np.rint(np.asarray(times_s) * ENVELOPE_RATE).astype(int)
        nearby = [self._attacks[np.clip(frames + step, 0, len(self._attacks) - 1)] for step in range(-2, 3)]
        loudest: NDArray[np.float64] = np.max(nearby, axis=0)
        return loudest

    def _path(self, wanted_s: NDArray[np.float64]) -> list[int]:
        """Return the index of the place each note takes, along the cheapest way through them all."""
        choices = [self._choices(time_s) for time_s in wanted_s]
        costs = self._place_costs(choices[0], wanted_s[0])
        came_from = []
        for index in range(1, len(choices)):
            before, after = choices[index - 1], choices[index]
            moved_before = self._places_s[before] - wanted_s[index - 1]
            moved_after = self._places_s[after] - wanted_s[index]
            closeness = np.exp((wanted_s[index - 1] - wanted_s[index]) / self._CLOSE_S)
            unlike = ((moved_after[None, :] - moved_before[:, None]) / self._UNLIKE_S) ** 2 * closeness
            ways = costs[:, None] + unlike + self._OUT_OF_ORDER_COST * (after[None, :] <= before[:, None])
            came_from.append(ways.argmin(0))
            costs = ways.min(0) + self._place_costs(after, wanted_s[index])
        step = int(costs.argmin())
        steps = [step]
        for previous in reversed(came_from):
            step = int(previous[step])
            steps.append(step)
        return [int(choice[step]) for choice, step in zip(choices, reversed(steps), strict=True)]

    def _choices(self, wanted_s: float) -> NDArray[np.int64]:
        """Return the places a note may take: those within reach, or else the nearest."""
        distance = np.abs(self._places_s - wanted_s)
        near = np.flatnonzero(distance <= self._REACH_S)
        return near if len(near) else np.array([distance.argmin()])

    def _place_costs(self, places: NDArray[np.int64], wanted_s: float) -> NDArray[np.float64]:
        """Return the cost of each place: more for a longer move, less for a louder attack."""
        moved = (self._places_s[places] - wanted_s) / self._MOVE_S
        costs: NDArray[np.float64] = moved**2 / 2 + self._finer_costs[places] - self._attack_at(self._places_s[places])
        return costs
