"""Tells an instrument's own notes from those leaking in from another."""

from collections.abc import Iterable
from pathlib import Path

import numpy as np
import soundfile as sf
from numpy.typing import NDArray

from yarg_pipeline.errors import PipelineError
from yarg_pipeline.transcription.notes import PlayedNote


class BleedFilter:
    """Passes the notes of a stem that are not louder in a rival instrument's stem."""

    _A4_PITCH = 69
    _A4_HZ = 440.0
    _SETTLE_S = 0.01
    _LISTEN_S = 0.12
    _SPECTRUM_SIZE = 16384
    _HARMONICS = (1, 2, 3)
    _PEAK_WIDTH = 0.012
    _SILENCE_POWER = 1e-12

    def __init__(self, stem: Path, rival: Path, *, min_lead_db: float) -> None:
        """Read both stems; a note must be at least `min_lead_db` louder in its own."""
        self._own, self._rate = self._read(stem)
        self._rival, rival_rate = self._read(rival)
        if self._rate != rival_rate:
            raise PipelineError(f"{stem.name} and {rival.name} have different sample rates")
        self._min_lead_db = min_lead_db

    def passed(self, notes: Iterable[PlayedNote]) -> list[PlayedNote]:
        """Return the notes that belong to the stem's own instrument."""
        return [note for note in notes if self._lead_db(note) >= self._min_lead_db]

    def _lead_db(self, note: PlayedNote) -> float:
        """Return how much louder a note is in its own stem."""
        return self._level_db(self._own, note) - self._level_db(self._rival, note)

    def _level_db(self, audio: NDArray[np.float32], note: PlayedNote) -> float:
        """Return how loud a note's lowest harmonics are in a stem."""
        length = int(self._LISTEN_S * self._rate)
        start = int((note.start_s + self._SETTLE_S) * self._rate)
        sound = audio[start : start + length]
        window = np.hanning(length)[: len(sound)]
        power = np.abs(np.fft.rfft(sound * window, self._SPECTRUM_SIZE)) ** 2
        pitch_hz = self._A4_HZ * 2 ** ((note.pitch - self._A4_PITCH) / 12)
        peaks = sum(self._peak(power, pitch_hz * harmonic) for harmonic in self._HARMONICS)
        return float(10 * np.log10(peaks + self._SILENCE_POWER))

    def _peak(self, power: NDArray[np.float64], pitch_hz: float) -> float:
        """Return the strongest power close to a pitch."""
        centre = pitch_hz * self._SPECTRUM_SIZE / self._rate
        lowest, highest = int(centre * (1 - self._PEAK_WIDTH)), int(centre * (1 + self._PEAK_WIDTH)) + 2
        return float(power[lowest:highest].max(initial=0))

    @staticmethod
    def _read(stem: Path) -> tuple[NDArray[np.float32], int]:
        """Return a stem as one channel, with its sample rate."""
        audio, rate = sf.read(stem, always_2d=True, dtype="float32")
        return audio.mean(1), rate
