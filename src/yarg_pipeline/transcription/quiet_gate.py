"""Leaves out strums too quiet to be played, such as what a stem holds of other sounds."""

from collections.abc import Sequence
from pathlib import Path

import numpy as np
import soundfile as sf

from yarg_pipeline.transcription.strum import Strum


class QuietGate:
    """Passes the strums that are not far quieter than the song's usual strum."""

    _LISTEN_S = 0.15
    _SILENCE_POWER = 1e-10

    def __init__(self, stem: Path, *, max_below_usual_db: float) -> None:
        """Read a stem, to leave out strums further than this below its usual one."""
        audio, self._rate = sf.read(stem, always_2d=True, dtype="float32")
        self._audio = audio.mean(1)
        self._max_below_usual_db = max_below_usual_db

    def passed(self, strums: Sequence[Strum]) -> list[Strum]:
        """Return the strums loud enough to chart."""
        if not strums:
            return []
        levels_db = np.array([self._level_db(strum.start_s) for strum in strums])
        quietest_db = np.median(levels_db) - self._max_below_usual_db
        return [strum for strum, level_db in zip(strums, levels_db, strict=True) if level_db >= quietest_db]

    def _level_db(self, start_s: float) -> float:
        """Return how loud the stem is as a strum starts."""
        sound = self._audio[int(start_s * self._rate) : int((start_s + self._LISTEN_S) * self._rate)]
        return float(10 * np.log10(np.mean(sound**2) + self._SILENCE_POWER)) if len(sound) else -np.inf
