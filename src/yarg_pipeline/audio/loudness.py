"""How loud a stem is at any moment."""

from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.signal import butter, sosfiltfilt


class Loudness:
    """Measures a stem, or one range of its pitches, quickly and as often as needed."""

    _SILENCE_POWER = 1e-10

    def __init__(self, stem: Path, band_hz: tuple[float, float] | None = None) -> None:
        """Read a stem."""
        audio, self._rate = sf.read(stem, always_2d=True, dtype="float32")
        mono = audio.mean(1, dtype="float64")
        if band_hz:
            mono = sosfiltfilt(butter(3, band_hz, "band", fs=self._rate, output="sos"), mono)
        self._energy = np.concatenate([[0.0], np.cumsum(mono**2)])

    @property
    def length_s(self) -> float:
        """How long the stem is."""
        return float((len(self._energy) - 1) / self._rate)

    def level_db(self, start_s: float, length_s: float) -> float:
        """Return how loud a moment is, in decibels below full scale."""
        last = len(self._energy) - 1
        start, end = (min(max(int(edge * self._rate), 0), last) for edge in (start_s, start_s + length_s))
        power = (self._energy[end] - self._energy[start]) / max(1, end - start)
        return float(10 * np.log10(max(power, 0) + self._SILENCE_POWER))

    def peak_db(self, around_s: float, span_s: tuple[float, float], *, length_s: float) -> float:
        """Return the loudest moment in a span, given as seconds before and after a time."""
        return max(self.level_db(around_s + offset, length_s) for offset in self._offsets(span_s, length_s))

    def dip_db(self, around_s: float, span_s: tuple[float, float], *, length_s: float) -> float:
        """Return the quietest moment in a span, given as seconds before and after a time."""
        return min(self.level_db(around_s + offset, length_s) for offset in self._offsets(span_s, length_s))

    @staticmethod
    def _offsets(span_s: tuple[float, float], length_s: float) -> list[float]:
        """Return where to measure in a span: twice in each length, as a moment can fall between two."""
        return [float(offset) for offset in np.arange(span_s[0], span_s[1], length_s / 2)]
