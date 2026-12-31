"""Tells new hits from the ringing of old ones."""

from collections.abc import Iterable
from dataclasses import replace
from pathlib import Path

import numpy as np
import soundfile as sf
from numpy.typing import NDArray

from yarg_pipeline.audio.onsets import Onset

_FRAMES_PER_S = 200
_SILENCE_POWER = 1e-14
# A hit is as loud as its first 60 ms, against the ringing from 100 to 10 ms before it.
_HIT_FRAMES = 12
_RINGING_FRAMES = (20, 2)
# A slow swell, as of a crash, can be noticed this long after it starts.
_SWELL_FRAMES = 36
_ATTACK_FRAMES = 4


def gate_onsets(path: Path, onsets: Iterable[Onset], *, min_rise_db: float, hold_s: float) -> list[Onset]:
    """Keep the onsets that rise above what is already ringing, each moved to where its sound starts.

    After one is kept, any other within `hold_s` is part of it.
    """
    levels = _levels_db(path)
    kept: list[Onset] = []
    held_until_s = 0.0
    for onset in sorted(onsets):
        frame = int(onset.time_s * _FRAMES_PER_S)
        if onset.time_s < held_until_s or _rise_db(levels, frame) < min_rise_db:
            continue
        held_until_s = onset.time_s + hold_s
        kept.append(replace(onset, time_s=_attack_frame(levels, frame) / _FRAMES_PER_S))
    return kept


def _levels_db(path: Path) -> NDArray[np.float64]:
    """Return a file's loudness in each frame, in decibels below full scale."""
    audio, rate = sf.read(path, always_2d=True, dtype="float32")
    energy = np.concatenate([[0.0], np.cumsum(audio.mean(1, dtype="float64") ** 2)])
    edges = np.rint(np.arange(len(audio) * _FRAMES_PER_S // rate + 1) * rate / _FRAMES_PER_S).astype(int)
    power = np.maximum(np.diff(energy[edges]), 0) / np.diff(edges)
    levels: NDArray[np.float64] = 10 * np.log10(power + _SILENCE_POWER)
    return levels


def _rise_db(levels: NDArray[np.float64], frame: int) -> float:
    """Return how far a hit rises above the ringing before it."""
    earliest, latest = _RINGING_FRAMES
    ringing = levels[max(0, frame - earliest) : max(1, frame - latest)]
    return float(levels[frame : frame + _HIT_FRAMES].max() - ringing.max())


def _attack_frame(levels: NDArray[np.float64], frame: int) -> int:
    """Return where the level climbs fastest in the swell up to a hit."""
    start = max(0, frame - _SWELL_FRAMES)
    swell = levels[start : frame + _ATTACK_FRAMES + 1]
    climb = swell[_ATTACK_FRAMES:] - swell[:-_ATTACK_FRAMES]
    return start + int(climb.argmax()) + _ATTACK_FRAMES // 2 if len(climb) else frame
