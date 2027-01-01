"""Finds which beats start the bars of a song."""

from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import soundfile as sf
from numpy.typing import NDArray

from yarg_pipeline.audio.tempo_finder import SteadyTempo


@dataclass(frozen=True)
class FirstBar:
    """When the first bar starts, and how much more the harmony changes there than on the next best beat."""

    at_s: float
    lead: float


class BarFinder:
    """Finds the beat of four on which bass and chords change most, as they do at the start of a bar."""

    _BEATS_PER_BAR = 4
    _LOWEST_HZ = 38
    _HIGHEST_HZ = 1000
    _POINTS = 1 << 15
    _LISTENED_SHARE = 0.95
    _USUAL_PERCENTILE = 60
    _PITCH_CLASSES = 12

    def __init__(self, stems: Sequence[Path]) -> None:
        """Take the stems that carry the harmony, such as bass and guitar."""
        self._stems = stems

    def first_bar(self, tempo: SteadyTempo) -> FirstBar:
        """Return the first bar of a song that holds a tempo."""
        beat_s = 60 / tempo.bpm
        changes = np.zeros(self._BEATS_PER_BAR)
        for stem in self._stems:
            change = self._changes(stem, tempo.first_beat_s, beat_s)
            changes += [change[beat :: self._BEATS_PER_BAR].mean() for beat in range(self._BEATS_PER_BAR)]
        best = int(changes.argmax())
        runner_up = np.delete(changes, best).max()
        return FirstBar(tempo.first_beat_s + best * beat_s, float(changes[best] / (runner_up or 1)) - 1)

    def _changes(self, stem: Path, first_beat_s: float, beat_s: float) -> NDArray[np.float64]:
        """Return how much a stem's pitches change on each beat, counting quiet beats for less."""
        pitches = self._pitches(stem, first_beat_s, beat_s)
        loudness = pitches.sum(axis=1)
        mixes = np.sqrt(pitches / (loudness[:, None] + 1e-6))
        presence = np.minimum(1, loudness / (np.percentile(loudness, self._USUAL_PERCENTILE) or 1))
        return np.concatenate([[0], np.linalg.norm(np.diff(mixes, axis=0), axis=1)]) * presence

    def _pitches(self, stem: Path, first_beat_s: float, beat_s: float) -> NDArray[np.float64]:
        """Return how strong each of the twelve notes is during each beat of a stem."""
        samples, rate = sf.read(stem, dtype="float32", always_2d=True)
        mono = samples.mean(axis=1)
        frequencies = np.fft.rfftfreq(self._POINTS, 1 / rate)
        heard = (frequencies > self._LOWEST_HZ) & (frequencies < self._HIGHEST_HZ)
        notes = np.rint(self._PITCH_CLASSES * np.log2(frequencies[heard] / 440)).astype(int) % self._PITCH_CLASSES
        length = min(self._POINTS, int(beat_s * self._LISTENED_SHARE * rate))
        window = np.hanning(length)
        starts = (np.arange(first_beat_s, len(mono) / rate - beat_s, beat_s) * rate).astype(int)
        return np.array(
            [
                np.bincount(notes, np.abs(np.fft.rfft(mono[start : start + length] * window, self._POINTS))[heard], 12)
                for start in starts
            ]
        )
