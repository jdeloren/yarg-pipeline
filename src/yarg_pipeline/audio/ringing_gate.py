"""Tells new hits from the ringing of old ones."""

from collections.abc import Iterable
from dataclasses import replace
from pathlib import Path

import numpy as np
import soundfile as sf
from numpy.typing import NDArray

from yarg_pipeline.audio.onsets import Onset


class RingingGate:
    """Passes the hits in a stem that rise above what is already ringing."""

    _FRAMES_PER_S = 200
    _SILENCE_POWER = 1e-14
    # A hit is as loud as the 60 ms from when it is noticed, against the ringing 100 to 10 ms before it starts.
    _HIT_FRAMES = 12
    _RINGING_FRAMES = (20, 2)
    # A slow swell, as of a crash, can be noticed this long after it starts.
    _SWELL_FRAMES = 36
    _ATTACK_FRAMES = 4

    def __init__(self, stem: Path, *, min_rise_db: float, hold_s: float) -> None:
        """Measure a stem's loudness, to pass hits that rise enough and come `hold_s` after the last."""
        self._levels_db = self._measure_levels_db(stem)
        self._min_rise_db = min_rise_db
        self._hold_s = hold_s

    def passed(self, onsets: Iterable[Onset]) -> list[Onset]:
        """Return the onsets that are new hits, each moved to where its sound starts."""
        kept: list[Onset] = []
        held_until_s = 0.0
        for onset in sorted(onsets):
            noticed = int(onset.time_s * self._FRAMES_PER_S)
            attack = self._attack_frame(noticed)
            start_s = attack / self._FRAMES_PER_S
            if start_s < held_until_s or self._rise_db(attack, noticed) < self._min_rise_db:
                continue
            held_until_s = start_s + self._hold_s
            kept.append(replace(onset, time_s=start_s))
        return kept

    def _measure_levels_db(self, stem: Path) -> NDArray[np.float64]:
        """Return a stem's loudness in each frame, in decibels below full scale."""
        audio, rate = sf.read(stem, always_2d=True, dtype="float32")
        energy = np.concatenate([[0.0], np.cumsum(audio.mean(1, dtype="float64") ** 2)])
        frames = np.arange(len(audio) * self._FRAMES_PER_S // rate + 1)
        edges = np.rint(frames * rate / self._FRAMES_PER_S).astype(int)
        power = np.maximum(np.diff(energy[edges]), 0) / np.diff(edges)
        levels: NDArray[np.float64] = 10 * np.log10(power + self._SILENCE_POWER)
        return levels

    def _rise_db(self, attack: int, noticed: int) -> float:
        """Return how far a hit rises above the ringing before it starts."""
        earliest, latest = self._RINGING_FRAMES
        ringing = self._levels_db[max(0, attack - earliest) : max(1, attack - latest)]
        return float(self._levels_db[noticed : noticed + self._HIT_FRAMES].max() - ringing.max())

    def _attack_frame(self, noticed: int) -> int:
        """Return where the level climbs fastest in the swell up to a hit."""
        start = max(0, noticed - self._SWELL_FRAMES)
        swell = self._levels_db[start : noticed + self._ATTACK_FRAMES + 1]
        climb = swell[self._ATTACK_FRAMES :] - swell[: -self._ATTACK_FRAMES]
        return start + int(climb.argmax()) + self._ATTACK_FRAMES // 2 if len(climb) else noticed
