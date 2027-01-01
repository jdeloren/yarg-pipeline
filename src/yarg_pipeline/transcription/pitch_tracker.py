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
    # A dip this deep is a repeat; the first one is the pitch, as later ones are octaves below.
    _REPEATS = 0.15
    # A frame is sung if it repeats at least this well, and is not far below the loudest singing.
    _LEAST_SUNG = 0.2
    _LOUD_PERCENTILE = 95
    _SILENCE_BELOW_DB = 35
    _LONGEST_BREAK_S = 0.08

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

    def sung_until(self, start_s: float, latest_s: float) -> float:
        """Return when singing that is under way at a time stops, hearing through short breaks."""
        sung = np.flatnonzero(~np.isnan(self.pitches(start_s, latest_s)))
        if not len(sung):
            return start_s
        breaks = np.flatnonzero(np.diff(sung) * self.FRAME_S > self._LONGEST_BREAK_S)
        last = sung[breaks[0]] if len(breaks) else sung[-1]
        return start_s + float(last + 1) * self.FRAME_S

    def _measure(
        self, sound: NDArray[np.float64]
    ) -> tuple[NDArray[np.float64], NDArray[np.float64], NDArray[np.float64]]:
        """Return each frame's pitch, how far it is from repeating exactly, and its loudness."""
        starts = np.rint(np.arange(0, len(sound) / self._RATE, self.FRAME_S) * self._RATE).astype(int)
        padded = np.pad(sound, (self._WINDOW, 2 * self._WINDOW))
        pitches, clarity, levels = [], [], []
        for first in range(0, len(starts), self._BLOCK_FRAMES):
            rows = starts[first : first + self._BLOCK_FRAMES, None] + np.arange(2 * self._WINDOW)
            frames = padded[rows]
            unlike = self._unlikeness(frames)
            lags = self._first_dips(unlike)
            pitches.append(69 + 12 * np.log2(self._RATE / self._refined(unlike, lags) / 440))
            clarity.append(unlike[np.arange(len(lags)), lags])
            levels.append(10 * np.log10(np.mean(frames**2, axis=1) + 1e-12))
        return np.concatenate(pitches), np.concatenate(clarity), np.concatenate(levels)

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

    def _first_dips(self, unlike: NDArray[np.float64]) -> NDArray[np.int64]:
        """Return the lag at the bottom of each frame's first deep dip, or its deepest if none is deep."""
        lowest_hz, highest_hz = self._PITCH_HZ
        shortest, longest = self._RATE // highest_hz, self._RATE // lowest_hz
        lags = np.arange(shortest, longest)
        here, before, after = (unlike[:, lags + step] for step in (0, -1, 1))
        bottoms = (here <= before) & (here <= after) & (here < self._REPEATS)
        first = bottoms.argmax(axis=1)
        return shortest + np.where(bottoms.any(axis=1), first, here.argmin(axis=1))

    @staticmethod
    def _refined(unlike: NDArray[np.float64], lags: NDArray[np.int64]) -> NDArray[np.float64]:
        """Return each lag moved to the bottom of the curve through it and its neighbours."""
        rows = np.arange(len(lags))
        before, here, after = (unlike[rows, lags + step] for step in (-1, 0, 1))
        bend = before - 2 * here + after
        shift = np.where(bend > 1e-9, (before - after) / np.maximum(2 * bend, 1e-9), 0)
        refined: NDArray[np.float64] = lags + np.clip(shift, -0.5, 0.5)
        return refined
