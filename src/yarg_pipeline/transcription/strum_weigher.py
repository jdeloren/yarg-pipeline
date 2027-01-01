"""Weighs how hard each strum is hit, against those around it."""

from collections.abc import Sequence
from dataclasses import replace
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.signal import butter, sosfiltfilt

from yarg_pipeline.transcription.strum import Strum


class StrumWeigher:
    """Measures the noise of the pick in a stem, which a hard strum makes more of whatever its chord."""

    _PICK_HZ = (1500, 12000)
    _LISTEN_S = 0.03
    _EITHER_SIDE_S = (-0.03, -0.02, -0.01, 0.0, 0.01, 0.02, 0.03)
    _AROUND_S = 5.0
    _SILENCE_POWER = 1e-10

    def __init__(self, stem: Path) -> None:
        """Measure a stem."""
        audio, self._rate = sf.read(stem, always_2d=True, dtype="float32")
        band = butter(4, self._PICK_HZ, "band", fs=self._rate, output="sos")
        self._energy = np.concatenate([[0.0], np.cumsum(sosfiltfilt(band, audio.mean(1)) ** 2)])

    def weighed(self, strums: Sequence[Strum]) -> list[Strum]:
        """Return the strums, each with how many dB harder it is hit than is usual around it."""
        starts = np.array([strum.start_s for strum in strums])
        levels_db = np.array([self._level_db(start_s) for start_s in starts])
        return [
            replace(
                strum, force_db=float(level_db - np.median(levels_db[np.abs(starts - strum.start_s) <= self._AROUND_S]))
            )
            for strum, level_db in zip(strums, levels_db, strict=True)
        ]

    def _level_db(self, start_s: float) -> float:
        """Return how loud the pick is at its loudest near a time."""
        firsts = [max(0, int((start_s + step_s) * self._rate)) for step_s in self._EITHER_SIDE_S]
        lasts = [first + int(self._LISTEN_S * self._rate) for first in firsts]
        firsts_and_lasts = np.minimum([firsts, lasts], len(self._energy) - 1)
        power = (self._energy[firsts_and_lasts[1]] - self._energy[firsts_and_lasts[0]]).max() / (
            self._LISTEN_S * self._rate
        )
        return float(10 * np.log10(max(power, 0) + self._SILENCE_POWER))
