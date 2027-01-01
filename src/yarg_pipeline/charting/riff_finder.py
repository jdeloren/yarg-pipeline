"""Finds riffs that come back later in a song."""

from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

from yarg_pipeline.transcription.chord import OCTAVE
from yarg_pipeline.transcription.strum import Strum


@dataclass(frozen=True)
class RiffFinder:
    """Matches each strum of a returning riff to the same strum the first time it was played.

    Passages are compared by the pitches struck on each beat, so a few missed or extra strums do not hide
    a match.
    """

    length_beats: int = 16
    likeness: float = 0.7
    same_place_beats: float = 0.26

    def first_times(self, strums: Sequence[Strum], beats: Sequence[float]) -> dict[int, int]:
        """Return the earlier strum for each that repeats one, both by index."""
        found: dict[int, int] = {}
        for beat, earlier in self._earlier_beats(self._pitches_by_beat(strums, beats)).items():
            for index in self._between(beats, beat, beat + 1):
                twin = self._twin(strums, beats, index, beat - earlier)
                if twin is not None:
                    found[index] = found.get(twin, twin)
        return found

    def _earlier_beats(self, pitches: NDArray[np.float64]) -> dict[int, int]:
        """Return the earlier beat each beat repeats, from the most alike passages that hold it."""
        starts = len(pitches) - self.length_beats + 1
        if starts <= self.length_beats:
            return {}
        passages = np.stack([pitches[start : start + self.length_beats].ravel() for start in range(starts)])
        sizes = np.linalg.norm(passages, axis=1, keepdims=True)
        passages = passages / np.maximum(sizes, 1e-9)
        alike = np.tril(passages @ passages.T, -self.length_beats)
        best = alike.max(1)
        earlier: dict[int, int] = {}
        for start in np.argsort(best):
            if best[start] >= self.likeness:
                source = int(alike[start].argmax())
                earlier |= {int(start) + step: source + step for step in range(self.length_beats)}
        return dict(sorted(earlier.items()))

    @staticmethod
    def _pitches_by_beat(strums: Sequence[Strum], beats: Sequence[float]) -> NDArray[np.float64]:
        """Return how strongly each of the twelve pitches is struck on each beat."""
        pitches = np.zeros((int(max(beats, default=0)) + 1, OCTAVE))
        for strum, beat in zip(strums, beats, strict=True):
            pitches[int(beat), strum.root % OCTAVE] += strum.strength
        return pitches

    def _twin(self, strums: Sequence[Strum], beats: Sequence[float], index: int, offset: int) -> int | None:
        """Return the strum of the same pitch at the same place in the earlier passage."""
        place, root = beats[index] - offset, strums[index].root % OCTAVE
        reach = self.same_place_beats
        twins = [
            other
            for other in self._between(beats, place - reach, place + reach)
            if other < index and strums[other].root % OCTAVE == root
        ]
        return min(twins, key=lambda other: abs(beats[other] - place), default=None)

    @staticmethod
    def _between(beats: Sequence[float], start: float, end: float) -> range:
        """Return the indexes of the strums from one beat up to another."""
        return range(int(np.searchsorted(beats, start)), int(np.searchsorted(beats, end)))
