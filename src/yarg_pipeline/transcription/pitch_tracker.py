"""Follows the pitch of one voice."""

from pathlib import Path

import numpy as np
import soundfile as sf
from numpy.typing import NDArray
from scipy.signal import resample_poly


class PitchTracker:
    """Hears the pitch a voice holds at each moment, with the YIN method: how soon its sound repeats."""

    FRAME_S = 0.01
    _RATE = 11025
    _WINDOW = 512
    _PITCH_HZ = (70, 900)
    _BLOCK_FRAMES = 2000
    # Of the lags at which a frame repeats, this many are weighed. Each octave lower costs this much, as a sound
    # that repeats also repeats after twice as long, and each semitone of a leap this much, up to an octave.
    _CANDIDATES = 5
    _OCTAVE_COST = 0.04
    _LEAP_COST = 0.01
    _WIDEST_LEAP = 12
    # A pitch this far below the loudest partial is not there. Two notes at once repeat together at such a pitch.
    _ABSENT_BELOW_DB = 50
    # A frame is sung if it repeats at least this well, and is not far below the loudest singing.
    _LEAST_SUNG = 0.2
    _LOUD_PERCENTILE = 95
    _SILENCE_BELOW_DB = 35

    def __init__(self, stem: Path) -> None:
        """Measure a vocal stem."""
        audio, rate = sf.read(stem, always_2d=True, dtype="float32")
        sound = resample_poly(audio.mean(1), self._RATE, rate) if rate != self._RATE else audio.mean(1)
        self._pitches, clarity, levels_db = self._measure(np.asarray(sound, dtype=np.float64))
        loud_db = np.percentile(levels_db, self._LOUD_PERCENTILE)
        self._is_sung = (clarity <= self._LEAST_SUNG) & (levels_db > loud_db - self._SILENCE_BELOW_DB)

    def pitches(self, start_s: float, end_s: float) -> NDArray[np.float64]:
        """Return the MIDI pitch in each frame of a stretch, or NaN where nothing is sung."""
        frames = slice(round(start_s / self.FRAME_S), round(end_s / self.FRAME_S))
        heard: NDArray[np.float64] = np.where(self._is_sung[frames], self._pitches[frames], np.nan)
        return heard

    def _measure(
        self, sound: NDArray[np.float64]
    ) -> tuple[NDArray[np.float64], NDArray[np.float64], NDArray[np.float64]]:
        """Return each frame's pitch, how far it is from repeating exactly, and its loudness."""
        starts = np.rint(np.arange(0, len(sound) / self._RATE, self.FRAME_S) * self._RATE).astype(int)
        padded = np.pad(sound, (self._WINDOW, 2 * self._WINDOW))
        unlikeness, absences, levels = [], [], []
        for first in range(0, len(starts), self._BLOCK_FRAMES):
            rows = starts[first : first + self._BLOCK_FRAMES, None] + np.arange(2 * self._WINDOW)
            frames = padded[rows]
            unlikeness.append(self._unlikeness(frames))
            absences.append(self._are_absent(frames))
            levels.append(10 * np.log10(np.mean(frames**2, axis=1) + 1e-12))
        unlike, absent = np.concatenate(unlikeness), np.concatenate(absences)
        lags = self._steadiest(unlike, absent)
        pitches = 69 + 12 * np.log2(self._RATE / self._refined(unlike, lags) / 440)
        rows = np.arange(len(lags))
        return pitches, unlike[rows, lags] + absent[rows, lags], np.concatenate(levels)

    def _unlikeness(self, frames: NDArray[np.float64]) -> NDArray[np.float64]:
        """Return how unlike itself each frame is when shifted by each lag, as a share of the shorter lags."""
        size = 4 * self._WINDOW
        products = np.fft.rfft(frames, size) * np.conj(np.fft.rfft(frames[:, : self._WINDOW], size))
        alike = np.fft.irfft(products, size)[:, : self._WINDOW]
        energy = np.cumsum(np.pad(frames**2, ((0, 0), (1, 0))), axis=1)
        shifted = energy[:, self._WINDOW : 2 * self._WINDOW] - energy[:, : self._WINDOW]
        difference = np.maximum(shifted[:, :1] + shifted - 2 * alike, 0)
        unlike: NDArray[np.float64] = (
            difference * np.arange(self._WINDOW) / np.maximum(np.cumsum(difference, axis=1), 1e-12)
        )
        unlike[:, 0] = 1
        return unlike

    def _are_absent(self, frames: NDArray[np.float64]) -> NDArray[np.bool_]:
        """Return whether each frame has no sound at the pitch of each lag."""
        size = 4 * self._WINDOW
        levels_db = 20 * np.log10(np.abs(np.fft.rfft(frames * np.hanning(frames.shape[1]), size)) + 1e-9)
        bins = np.rint(size / np.maximum(np.arange(self._WINDOW), 2)).astype(int)
        absent: NDArray[np.bool_] = levels_db[:, bins] < levels_db.max(axis=1, keepdims=True) - self._ABSENT_BELOW_DB
        return absent

    def _steadiest(self, unlike: NDArray[np.float64], absent: NDArray[np.bool_]) -> NDArray[np.int64]:
        """Return each frame's lag on the path that repeats best and leaps least, as a voice glides.

        On its own, a frame whose third overtone is loud can seem to repeat three times as fast as it does.
        """
        lowest_hz, highest_hz = self._PITCH_HZ
        shortest, longest = self._RATE // highest_hz, self._RATE // lowest_hz
        lags = np.arange(shortest, longest)
        here, before, after = (unlike[:, lags + step] for step in (0, -1, 1))
        depths = np.where((here <= before) & (here <= after), here, 1 + here) + absent[:, lags]
        chosen = np.argsort(depths, axis=1)[:, : self._CANDIDATES]
        semitones = 12 * np.log2(lags[chosen])
        costs = np.take_along_axis(depths, chosen, axis=1) + self._OCTAVE_COST * semitones / 12
        came_from = np.zeros_like(chosen)
        for frame in range(1, len(chosen)):
            leaps = np.minimum(np.abs(semitones[frame][:, None] - semitones[frame - 1]), self._WIDEST_LEAP)
            totals = costs[frame - 1] + self._LEAP_COST * leaps
            came_from[frame] = totals.argmin(axis=1)
            costs[frame] += totals.min(axis=1)
        path = np.zeros(len(chosen), dtype=np.int64)
        path[-1] = costs[-1].argmin()
        for frame in range(len(chosen) - 1, 0, -1):
            path[frame - 1] = came_from[frame, path[frame]]
        return lags[chosen[np.arange(len(chosen)), path]]

    @staticmethod
    def _refined(unlike: NDArray[np.float64], lags: NDArray[np.int64]) -> NDArray[np.float64]:
        """Return each lag moved to the bottom of the curve through it and its neighbours."""
        rows = np.arange(len(lags))
        before, here, after = (unlike[rows, lags + step] for step in (-1, 0, 1))
        bend = before - 2 * here + after
        shift = np.where(bend > 1e-9, (before - after) / np.maximum(2 * bend, 1e-9), 0)
        refined: NDArray[np.float64] = lags + np.clip(shift, -0.5, 0.5)
        return refined
