"""Hears crashes with the kicks they are struck with."""

from collections.abc import Iterable, Sequence
from dataclasses import replace
from pathlib import Path

import numpy as np

from yarg_pipeline.audio.loudness import Loudness
from yarg_pipeline.audio.onsets import Onset


class KickedCrashes:
    """Finds the crashes that only make sense beside the kick.

    A drummer nearly always kicks with a crash. So a crash that seems to start just before a kick, and swells
    with it, belongs to the kick. And a second crash struck while the first is at its loudest hardly makes the
    stem louder: it dips as the kick lands, and comes back as loud as a new one.
    """

    _LENGTH_S = 0.03
    _TOGETHER_S = 0.04
    _EARLY_S = 0.13
    _MIN_SWELL_DB = 6
    _BEFORE_S = (-0.08, -0.02)
    _DIP_S = (0.01, 0.12)
    _BACK_S = (0.08, 0.34)
    _FRESH_S = (0.0, 0.3)
    # Coming back to this far below a usual crash is as loud as a new one.
    _FULL_DB = 2

    def __init__(self, stem: Path, kicks: Iterable[Onset], *, min_surge_db: float) -> None:
        """Take a crash stem, the kicks, and how far a ringing crash must come back to have been struck again."""
        self._loudness = Loudness(stem)
        self._kicks_s = np.array([kick.time_s for kick in kicks])
        self._min_surge_db = min_surge_db

    def completed(self, crashes: Sequence[Onset]) -> list[Onset]:
        """Return the crashes, those struck with a kick in time with it, and the second ones among them."""
        if not crashes or not len(self._kicks_s):
            return list(crashes)
        aligned = [self._aligned(crash) for crash in crashes]
        usual_db = float(np.median([self._peak_db(crash.time_s, self._FRESH_S) for crash in aligned]))
        found = list(aligned)
        for kick_s in self._kicks_s:
            if self._is_ringing(kick_s, [crash.time_s for crash in found]) and self._surges(kick_s, usual_db):
                found.append(Onset(float(kick_s), 1.0))
        return sorted(found)

    def _aligned(self, crash: Onset) -> Onset:
        """Return a crash at the time of the kick it swells with, if it seemed to start before it."""
        early_by_s = self._kicks_s - crash.time_s
        if np.abs(early_by_s).min() <= self._TOGETHER_S:
            return crash
        with_it = self._kicks_s[(early_by_s > 0) & (early_by_s <= self._EARLY_S)]
        if not len(with_it):
            return crash
        kick_s = float(with_it[0])
        swell_db = self._peak_db(kick_s, self._FRESH_S) - self._peak_db(kick_s, self._BEFORE_S)
        return replace(crash, time_s=kick_s) if swell_db >= self._MIN_SWELL_DB else crash

    def _is_ringing(self, kick_s: float, crashes_s: Sequence[float]) -> bool:
        """Return whether a crash struck before a kick has no other crash near enough to explain what follows."""
        ages_s = [kick_s - crash_s for crash_s in crashes_s]
        is_explained = any(-self._BACK_S[1] < age_s <= self._EARLY_S for age_s in ages_s)
        return not is_explained and max(ages_s) > self._EARLY_S

    def _surges(self, kick_s: float, usual_db: float) -> bool:
        """Return whether a ringing crash dips as a kick lands, and comes back as loud as a new one."""
        back_db = self._peak_db(kick_s, self._BACK_S)
        dip_db = self._loudness.dip_db(kick_s, self._DIP_S, length_s=self._LENGTH_S)
        return back_db - dip_db >= self._min_surge_db and back_db >= usual_db - self._FULL_DB

    def _peak_db(self, time_s: float, span_s: tuple[float, float]) -> float:
        """Return how loud the crashes get in a span."""
        return self._loudness.peak_db(time_s, span_s, length_s=self._LENGTH_S)
