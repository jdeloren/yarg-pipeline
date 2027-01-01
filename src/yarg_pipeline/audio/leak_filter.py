"""Leaves out the sound one drum makes in another's stem."""

from collections.abc import Iterable
from pathlib import Path

import numpy as np
import soundfile as sf
from numpy.typing import NDArray

from yarg_pipeline.audio.onsets import Onset


class LeakFilter:
    """Passes the hits that are not a far louder drum, struck at that moment or just before, heard through."""

    # A leak can be noticed a little before the drum it comes from, or well into that drum's sound.
    _EARLY_S = 0.03
    _LATE_S = 0.08
    _HIT_S = 0.07
    _SILENCE = 1e-7

    def __init__(self, stem: Path, louder: Path, struck: Iterable[Onset], *, min_lead_db: float) -> None:
        """Take a stem, the one that may leak into it, when that is struck, and how much louder it must then be."""
        self._audio, self._rate = self._read(stem)
        self._louder_audio, self._louder_rate = self._read(louder)
        self._struck_s = np.array([onset.time_s for onset in struck])
        self._min_lead_db = min_lead_db

    def passed(self, onsets: Iterable[Onset]) -> list[Onset]:
        """Return the onsets that are hits of their own."""
        return [onset for onset in onsets if not self._is_leak(onset.time_s)]

    def _is_leak(self, time_s: float) -> bool:
        """Return whether a far louder hit explains one."""
        late_by_s = time_s - self._struck_s
        causes = self._struck_s[(late_by_s >= -self._EARLY_S) & (late_by_s <= self._LATE_S)]
        level_db = self._peak_db(self._audio, self._rate, time_s)
        return any(
            self._peak_db(self._louder_audio, self._louder_rate, cause) - level_db >= self._min_lead_db
            for cause in causes
        )

    def _peak_db(self, audio: NDArray[np.float32], rate: int, time_s: float) -> float:
        """Return how loud a hit gets."""
        hit = audio[max(0, int((time_s - self._EARLY_S) * rate)) : int((time_s + self._HIT_S) * rate)]
        return float(20 * np.log10(np.abs(hit).max(initial=0) + self._SILENCE))

    @staticmethod
    def _read(stem: Path) -> tuple[NDArray[np.float32], int]:
        """Return a stem as one channel, and its rate."""
        audio, rate = sf.read(stem, always_2d=True, dtype="float32")
        mono: NDArray[np.float32] = audio.mean(1)
        return mono, rate
