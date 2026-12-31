"""Finds hits in audio."""

from dataclasses import dataclass
from pathlib import Path

import numpy as np
import soundfile as sf
from numpy.typing import NDArray
from scipy.signal import find_peaks, stft

ENVELOPE_RATE = 200  # samples per second

_WINDOW_SAMPLES = 1024
_HOP_SAMPLES = 220
_LOUDNESS_GAIN = 100
# How late the envelope peaks after a hit begins, against hits placed by hand on a waveform.
_PEAK_DELAY_S = 0.010
_LOUD_PERCENTILE = 99.5
# How far a peak must stand out from those beside it, as a share of the sensitivity.
_DISTINCT_SHARE = 0.8
_RIPPLE_SHARE = 0.1


@dataclass(frozen=True, order=True)
class Onset:
    """A moment a sound starts, with its strength from 0 to 1."""

    time_s: float
    strength: float


def onset_envelope(path: Path) -> NDArray[np.float64]:
    """Return how sharply the sound rises at each moment, at ENVELOPE_RATE."""
    audio, rate = sf.read(path, always_2d=True, dtype="float32")
    _, times, spectrum = stft(audio.mean(1), rate, nperseg=_WINDOW_SAMPLES, noverlap=_WINDOW_SAMPLES - _HOP_SAMPLES)
    level = np.log1p(_LOUDNESS_GAIN * np.abs(spectrum))
    rise = np.maximum(0, np.diff(level, axis=1)).sum(0)
    grid = np.arange(0, len(audio) / rate, 1 / ENVELOPE_RATE)
    envelope: NDArray[np.float64] = np.interp(grid + _PEAK_DELAY_S, times[1:], rise)
    return envelope


def find_onsets(
    path: Path, *, sensitivity: float = 0.25, min_gap_s: float = 0.06, keep_ripples: bool = False
) -> list[Onset]:
    """Return each hit in a single-instrument stem, in time order.

    A hit counts when its strength reaches `sensitivity`, a share of the stem's loudest hits.
    `keep_ripples` also returns peaks that barely stand out from a stronger one beside them, for a gate
    to judge: the start of a crash can be one.
    """
    envelope = onset_envelope(path)
    loud = np.percentile(envelope, _LOUD_PERCENTILE)
    if loud <= 0:
        return []
    peaks, found = find_peaks(
        envelope / loud,
        height=sensitivity,
        prominence=sensitivity * (_RIPPLE_SHARE if keep_ripples else _DISTINCT_SHARE),
        distance=max(1, int(min_gap_s * ENVELOPE_RATE)),
    )
    return [
        Onset(peak / ENVELOPE_RATE, min(1.0, float(height)))
        for peak, height in zip(peaks, found["peak_heights"], strict=True)
    ]
