"""Gathers notes into strums, and tells power chords from lone notes."""

from collections.abc import Iterable, Iterator
from pathlib import Path

import numpy as np
import soundfile as sf
from numpy.typing import NDArray

from yarg_pipeline.transcription.notes import PlayedNote
from yarg_pipeline.transcription.strum import FIFTH, Strum


class StrumListener:
    """Hears a stem's notes as strums.

    A note detector misses some fifths, and takes others from the overtones of a lone string. So a strum
    is given a fifth only if the stem holds that fifth's own overtones.
    """

    _A4_PITCH = 69
    _A4_HZ = 440.0
    # The part of a strum that is listened to, past the noise of the pick.
    _SETTLE_S = 0.02
    _LISTEN_S = 0.15
    _SHORTEST_LISTEN_S = 0.05
    _SPECTRUM_SIZE = 65536
    # A lone string sounds only at whole multiples of its pitch. A fifth adds its own, at 1.5 and 4.5 times.
    _FIFTH_OVERTONES = (1, 3)
    _PEAK_WIDTH = 0.012
    _SURROUNDINGS = (0.03, 0.22)

    def __init__(self, stem: Path, *, together_s: float = 0.05, min_fifth_db: float = 10) -> None:
        """Read the stem the notes came from, and take how close notes of a strum are and how clear a fifth is."""
        self._together_s = together_s
        self._min_fifth_db = min_fifth_db
        audio, self._rate = sf.read(stem, always_2d=True, dtype="float32")
        self._audio: NDArray[np.float32] = audio.mean(1)
        self._frequencies = np.fft.rfftfreq(self._SPECTRUM_SIZE, 1 / self._rate)

    def listen(self, notes: Iterable[PlayedNote]) -> list[Strum]:
        """Return the notes as strums, each with a fifth only if it can be heard."""
        return [
            strum.with_fifth() if self._sounds_fifth(strum) else strum.without_fifth() for strum in self._strums(notes)
        ]

    def _strums(self, notes: Iterable[PlayedNote]) -> Iterator[Strum]:
        """Yield notes that start together as one strum."""
        group: list[PlayedNote] = []
        for note in sorted(notes, key=lambda note: note.start_s):
            if group and note.start_s - group[0].start_s >= self._together_s:
                yield Strum.of(group)
                group = []
            group.append(note)
        if group:
            yield Strum.of(group)

    def _sounds_fifth(self, strum: Strum) -> bool:
        """Return whether the overtones of a fifth stand out in a strum."""
        start = int((strum.start_s + self._SETTLE_S) * self._rate)
        sound = self._audio[start : start + int(self._LISTEN_S * self._rate)]
        if len(sound) < self._SHORTEST_LISTEN_S * self._rate:
            return False
        spectrum = np.abs(np.fft.rfft(sound * np.hanning(len(sound)), self._SPECTRUM_SIZE))
        fifth_hz = self._A4_HZ * 2 ** ((strum.root + FIFTH - self._A4_PITCH) / 12)
        heights_db = (self._height_db(spectrum, fifth_hz * overtone) for overtone in self._FIFTH_OVERTONES)
        return all(height_db >= self._min_fifth_db for height_db in heights_db)

    def _height_db(self, spectrum: NDArray[np.float64], pitch_hz: float) -> float:
        """Return how far a pitch stands above the sound around it."""
        distance = np.abs(self._frequencies / pitch_hz - 1)
        nearest, furthest = self._SURROUNDINGS
        peak = spectrum[distance < self._PEAK_WIDTH].max()
        around = np.median(spectrum[(distance > nearest) & (distance < furthest)])
        return float(20 * np.log10(peak / around)) if peak > 0 < around else 0.0
