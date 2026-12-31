"""Finds the steady tempo behind a song."""

from dataclasses import dataclass
from pathlib import Path

import numpy as np
from numpy.typing import NDArray

from yarg_pipeline.audio.onsets import ENVELOPE_RATE, onset_envelope
from yarg_pipeline.errors import PipelineError

_SAMPLES_PER_MINUTE = 60 * ENVELOPE_RATE
_CLIP_PERCENTILE = 98
_SEARCH_BPM = 0.5
_COARSE_STEP_BPM = 0.01
_FINE_STEP_BPM = 0.001
_DRIFT_WINDOW_SAMPLES = 16 * ENVELOPE_RATE
_TRUSTED_SCORE = 1.0


@dataclass(frozen=True)
class SteadyTempo:
    """One tempo for a whole song, and how far the song strays from it."""

    bpm: float
    first_beat_s: float
    worst_drift_s: float


@dataclass(frozen=True, order=True)
class _Fit:
    """How well a beat grid lands on the hits, and where its first beat falls."""

    score: float
    phase_samples: float
    bpm: float


def steady_tempo(path: Path, near_bpm: float) -> SteadyTempo:
    """Refine a rough tempo into the one that best fits the whole song.

    A large drift in the result means the song does not hold one tempo, or `near_bpm` was wrong.
    The search narrows in two steps, as over a whole song even 0.01 BPM is a visible error.
    """
    envelope = _normalized(onset_envelope(path))
    coarse = _best_fit(envelope, np.arange(near_bpm - _SEARCH_BPM, near_bpm + _SEARCH_BPM, _COARSE_STEP_BPM))
    fine = np.arange(coarse.bpm - _COARSE_STEP_BPM, coarse.bpm + _COARSE_STEP_BPM, _FINE_STEP_BPM)
    best = _best_fit(envelope, fine)
    return SteadyTempo(best.bpm, best.phase_samples / ENVELOPE_RATE, _worst_drift_s(envelope, best))


def _normalized(envelope: NDArray[np.float64]) -> NDArray[np.float64]:
    """Return the envelope with its loudest hits clipped, centred on 0 with a spread of 1."""
    clipped = np.minimum(envelope, np.percentile(envelope, _CLIP_PERCENTILE))
    return (clipped - clipped.mean()) / (clipped.std() or 1)


def _best_fit(envelope: NDArray[np.float64], tempos: NDArray[np.float64]) -> _Fit:
    """Return the tempo and phase whose beats land hardest over the whole song."""
    whole = (0, len(envelope))
    return max(_fit(envelope, whole, float(bpm), np.arange(0, _SAMPLES_PER_MINUTE / bpm)) for bpm in tempos)


def _fit(envelope: NDArray[np.float64], span: tuple[int, int], bpm: float, phases: NDArray[np.float64]) -> _Fit:
    """Return the phase whose beats land hardest within a span of samples."""
    period = _SAMPLES_PER_MINUTE / bpm
    beats = np.arange(np.ceil(span[0] / period), np.floor(span[1] / period)) * period
    index = np.rint(phases[:, None] + beats).astype(int)
    scores = envelope[np.clip(index, 0, len(envelope) - 1)].mean(1)
    best = int(scores.argmax())
    return _Fit(float(scores[best]), float(phases[best]), bpm)


def _worst_drift_s(envelope: NDArray[np.float64], best: _Fit) -> float:
    """Return the furthest any passage's beat strays from the song's, skipping passages too quiet to trust."""
    quarter_beat = _SAMPLES_PER_MINUTE / best.bpm / 4
    nearby = np.arange(best.phase_samples - quarter_beat, best.phase_samples + quarter_beat)
    starts = range(0, len(envelope) - _DRIFT_WINDOW_SAMPLES, _DRIFT_WINDOW_SAMPLES)
    fits = [_fit(envelope, (start, start + _DRIFT_WINDOW_SAMPLES), best.bpm, nearby) for start in starts]
    drifts = [abs(fit.phase_samples - best.phase_samples) for fit in fits if fit.score > _TRUSTED_SCORE]
    if not drifts:
        raise PipelineError(f"no steady beat found near {best.bpm:.1f} BPM")
    return max(drifts) / ENVELOPE_RATE
