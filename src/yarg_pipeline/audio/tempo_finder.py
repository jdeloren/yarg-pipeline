"""Finds the steady tempo behind a song."""

from dataclasses import dataclass
from pathlib import Path

import numpy as np
from numpy.typing import NDArray

from yarg_pipeline.audio.onsets import ENVELOPE_RATE, onset_envelope
from yarg_pipeline.errors import PipelineError


@dataclass(frozen=True)
class SteadyTempo:
    """One tempo for a whole song, and how far the song strays from it."""

    bpm: float
    first_beat_s: float
    worst_drift_s: float


@dataclass(frozen=True, order=True)
class BeatFit:
    """How well a beat grid lands on the hits, and where its first beat falls."""

    score: float
    phase_samples: float
    bpm: float


class TempoFinder:
    """Finds the tempo whose beats land hardest on a stem's hits."""

    _SAMPLES_PER_MINUTE = 60 * ENVELOPE_RATE
    _CLIP_PERCENTILE = 98
    _SEARCH_BPM = 0.5
    _COARSE_STEP_BPM = 0.01
    _FINE_STEP_BPM = 0.001
    _DRIFT_WINDOW_SAMPLES = 16 * ENVELOPE_RATE
    _TRUSTED_SCORE = 1.0
    # Beats people count are in this range; a pulse weaker than this is no steady tempo.
    _SLOWEST_BPM = 70
    _FASTEST_BPM = 180
    _STEADY_PULSE = 0.08
    _PULSE_STEP_BPM = 0.05

    def __init__(self, stem: Path) -> None:
        """Listen to a stem for its hits."""
        envelope = onset_envelope(stem)
        clipped = np.minimum(envelope, np.percentile(envelope, self._CLIP_PERCENTILE))
        self._envelope = (clipped - clipped.mean()) / (clipped.std() or 1)

    def find(self) -> SteadyTempo:
        """Find the tempo of a song that holds one, or refuse a song that does not."""
        tempos = np.arange(self._SLOWEST_BPM, self._FASTEST_BPM, self._PULSE_STEP_BPM)
        points = round(self._SAMPLES_PER_MINUTE / self._PULSE_STEP_BPM)
        # Each point of the spectrum is a pulse, one step of tempo faster than the last.
        pulses = np.abs(np.fft.rfft(self._envelope, max(points, len(self._envelope)))) / len(self._envelope)
        bins = np.rint(tempos / self._SAMPLES_PER_MINUTE * max(points, len(self._envelope))).astype(int)
        strongest = int(pulses[bins].argmax())
        if pulses[bins[strongest]] < self._STEADY_PULSE:
            raise PipelineError("the song does not seem to hold one tempo; give --bpm if it does")
        return self.near(float(tempos[strongest]))

    def near(self, bpm: float) -> SteadyTempo:
        """Refine a rough tempo into the one that best fits the whole song.

        A large drift in the result means the song does not hold one tempo, or the rough one was wrong.
        The search narrows in two steps, as over a whole song even 0.01 BPM is a visible error.
        """
        coarse = self._best_fit(np.arange(bpm - self._SEARCH_BPM, bpm + self._SEARCH_BPM, self._COARSE_STEP_BPM))
        reach = self._COARSE_STEP_BPM
        best = self._best_fit(np.arange(coarse.bpm - reach, coarse.bpm + reach, self._FINE_STEP_BPM))
        return SteadyTempo(best.bpm, best.phase_samples / ENVELOPE_RATE, self._worst_drift_s(best))

    def _best_fit(self, tempos: NDArray[np.float64]) -> BeatFit:
        """Return the tempo and phase whose beats land hardest over the whole song."""
        whole = (0, len(self._envelope))
        return max(self._fit(whole, float(bpm), np.arange(0, self._SAMPLES_PER_MINUTE / bpm)) for bpm in tempos)

    def _fit(self, span: tuple[int, int], bpm: float, phases: NDArray[np.float64]) -> BeatFit:
        """Return the phase whose beats land hardest within a span of samples."""
        period = self._SAMPLES_PER_MINUTE / bpm
        beats = np.arange(np.ceil(span[0] / period), np.floor(span[1] / period)) * period
        index = np.rint(phases[:, None] + beats).astype(int)
        scores = self._envelope[np.clip(index, 0, len(self._envelope) - 1)].mean(1)
        best = int(scores.argmax())
        return BeatFit(float(scores[best]), float(phases[best]), bpm)

    def _worst_drift_s(self, best: BeatFit) -> float:
        """Return the furthest any passage's beat strays from the song's, skipping ones too quiet to trust."""
        quarter_beat = self._SAMPLES_PER_MINUTE / best.bpm / 4
        nearby = np.arange(best.phase_samples - quarter_beat, best.phase_samples + quarter_beat)
        window = self._DRIFT_WINDOW_SAMPLES
        starts = range(0, len(self._envelope) - window, window)
        fits = [self._fit((start, start + window), best.bpm, nearby) for start in starts]
        drifts = [abs(fit.phase_samples - best.phase_samples) for fit in fits if fit.score > self._TRUSTED_SCORE]
        if not drifts:
            raise PipelineError(f"no steady beat found near {best.bpm:.1f} BPM")
        return max(drifts) / ENVELOPE_RATE
