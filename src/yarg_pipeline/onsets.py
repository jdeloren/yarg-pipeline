"""Find hits in audio, and the steady tempo behind them."""

from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.signal import find_peaks, stft

RATE = 200  # onset envelope samples per second
_HOP = 220
# The spectral window starts to react before a hit reaches its centre, and the peak
# lands slightly late overall. Measured against hits placed by hand on the waveform.
_LATE = 0.010


def envelope(path: Path) -> np.ndarray:
    """How sharply the sound rises at each moment, in RATE samples per second."""
    audio, rate = sf.read(path, always_2d=True, dtype="float32")
    _, times, spec = stft(audio.mean(1), rate, nperseg=1024, noverlap=1024 - _HOP)
    level = np.log1p(100 * np.abs(spec))
    rise = np.maximum(0, np.diff(level, axis=1)).sum(0)
    grid = np.arange(0, len(audio) / rate, 1 / RATE)
    return np.interp(grid + _LATE, times[1:], rise)


def hits(path: Path, sensitivity: float = 0.25, gap: float = 0.06) -> list[tuple[float, float]]:
    """(time in seconds, strength from 0 to 1) for each hit in a single-instrument stem."""
    env = envelope(path)
    loud = np.percentile(env, 99.5)
    if loud <= 0:
        return []
    env = env / loud
    peaks, info = find_peaks(
        env, height=sensitivity, prominence=sensitivity * 0.8, distance=max(1, int(gap * RATE))
    )
    return [(p / RATE, float(min(1, h))) for p, h in zip(peaks, info["peak_heights"])]


def steady_tempo(path: Path, near: float) -> tuple[float, float, float]:
    """Refine an approximate tempo into the one that best fits the whole song.

    Returns (BPM, time of the first beat, worst drift in seconds). A large drift means
    the song does not hold one tempo, or `near` was wrong.
    """
    env = envelope(path)
    env = np.minimum(env, np.percentile(env, 98))
    env = (env - env.mean()) / (env.std() or 1)

    def fit(start: float, stop: float, bpm: float, phases: np.ndarray) -> tuple[float, float]:
        period = 60 * RATE / bpm
        beats = np.arange(np.ceil(start / period), np.floor(stop / period)) * period
        index = np.rint(phases[:, None] + beats).astype(int)
        score = env[np.clip(index, 0, len(env) - 1)].mean(1)
        return float(score.max()), float(phases[score.argmax()])

    def search(tempos: np.ndarray) -> tuple[float, float, float]:
        return max(
            (*fit(0, len(env), b, np.arange(0, 60 * RATE / b)), float(b)) for b in tempos
        )

    # Over a whole song even 0.01 BPM matters, so narrow the search in two steps.
    _, _, bpm = search(np.arange(near - 0.5, near + 0.5, 0.01))
    _, phase, bpm = search(np.arange(bpm - 0.01, bpm + 0.01, 0.001))

    quarter = 15 * RATE / bpm
    nearby = np.arange(phase - quarter, phase + quarter)
    drifts = []
    for start in range(0, len(env) - 16 * RATE, 16 * RATE):
        score, local = fit(start, start + 16 * RATE, bpm, nearby)
        if score > 1:  # skip passages too quiet to trust
            drifts.append(abs(local - phase))
    if not drifts:
        raise ValueError("no steady beat found")
    return bpm, phase / RATE, max(drifts) / RATE
