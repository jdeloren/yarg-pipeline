"""Hears a string picked again at the same pitch, which a note detector takes for one long note."""

from collections.abc import Iterable, Sequence
from dataclasses import dataclass, replace
from pathlib import Path

import numpy as np
import soundfile as sf
from numpy.typing import NDArray
from scipy.signal import butter, find_peaks, sosfiltfilt

from yarg_pipeline.transcription.strum import Strum


@dataclass(frozen=True)
class AttackBand:
    """A range of pitch in which a pick stroke shows, how late it peaks there and the most it can count."""

    lowest_hz: float
    highest_hz: float
    delay_s: float
    most_db: float


class RepickListener:
    """Adds the strokes missing between a stem's strums."""

    _FRAMES_PER_S = 200
    _BANDS = (AttackBand(60, 400, 0.065, 12), AttackBand(400, 2000, 0.005, 10), AttackBand(2000, 8000, 0.010, 10))
    _SMOOTHING_FRAMES = 3
    _SILENCE_POWER = 1e-8
    # A stroke climbs from its quietest in the 60 ms before it to its loudest in the 60 ms after.
    _REACH_FRAMES = 12
    _OVERLAP_FRAMES = 2
    # A stroke this close to a strum is that strum; one this long after belongs to no strum.
    _SAME_STROKE_S = 0.08
    _STILL_RINGING_S = 0.27
    _STRENGTH = 0.45

    def __init__(self, stem: Path, *, min_attack_db: float, fastest_picking_s: float = 0.11) -> None:
        """Measure a stem's pick strokes, to add those that climb enough. Peaks too close are one stroke."""
        self._fastest_picking_s = fastest_picking_s
        self._attack_db = self._measure_attack_db(stem)
        self._min_attack_db = min_attack_db

    def completed(self, strums: Sequence[Strum]) -> list[Strum]:
        """Return the strums with the missed strokes among them, each at the pitch already ringing."""
        found = sorted(strums, key=lambda strum: strum.start_s)
        for time_s in self._stroke_times_s():
            starts = np.array([strum.start_s for strum in found])
            if missed := self._missed(time_s, found, starts):
                found.insert(int(np.searchsorted(starts, time_s)), missed)
        return found

    def _stroke_times_s(self) -> Iterable[float]:
        """Return when the strong strokes fall."""
        gap = int(self._fastest_picking_s * self._FRAMES_PER_S)
        peaks, _ = find_peaks(self._attack_db, height=self._min_attack_db, distance=gap)
        peaks = peaks[np.diff(peaks, prepend=-gap) >= gap]
        return [float(peak) / self._FRAMES_PER_S for peak in peaks]

    def _missed(self, time_s: float, strums: Sequence[Strum], starts: NDArray[np.float64]) -> Strum | None:
        """Return the strum a stroke makes, or None if it is already there or no single string is ringing."""
        after = int(np.searchsorted(starts, time_s))
        if after == 0 or np.abs(starts - time_s).min() < self._SAME_STROKE_S:
            return None
        ringing = strums[after - 1]
        if ringing.chord or time_s - ringing.start_s > self._STILL_RINGING_S:
            return None
        return replace(ringing, start_s=time_s, end_s=time_s + self._SAME_STROKE_S, strength=self._STRENGTH)

    def _measure_attack_db(self, stem: Path) -> NDArray[np.float64]:
        """Return how sharply a stem's sound climbs at each frame, summed over the bands."""
        audio, rate = sf.read(stem, always_2d=True, dtype="float32")
        mono = audio.mean(1)
        attack_db = np.zeros(len(mono) * self._FRAMES_PER_S // rate)
        for band in self._BANDS:
            attack_db += self._climb_db(mono, rate, band)
        return attack_db

    def _climb_db(self, audio: NDArray[np.float32], rate: int, band: AttackBand) -> NDArray[np.float64]:
        """Return how far one band climbs at each frame."""
        band_pass = butter(3, [band.lowest_hz, band.highest_hz], "band", fs=rate, output="sos")
        energy = np.concatenate([[0.0], np.cumsum(sosfiltfilt(band_pass, audio) ** 2)])
        edges = np.rint(np.arange(len(audio) * self._FRAMES_PER_S // rate + 1) * rate / self._FRAMES_PER_S).astype(int)
        power = np.maximum(np.diff(energy[edges]), 0) / np.diff(edges)
        smooth = np.convolve(power, np.ones(self._SMOOTHING_FRAMES) / self._SMOOTHING_FRAMES, "same")
        levels = 10 * np.log10(smooth + self._SILENCE_POWER)
        size = self._REACH_FRAMES + self._OVERLAP_FRAMES
        padded = np.pad(levels, size, mode="edge")
        windows = np.lib.stride_tricks.sliding_window_view(padded, size)
        centre = np.arange(len(levels)) + size + round(band.delay_s * self._FRAMES_PER_S)
        centre = np.minimum(centre, len(windows) - 1)
        loudest = windows[centre - self._OVERLAP_FRAMES].max(1)
        quietest = windows[centre - self._REACH_FRAMES].min(1)
        climb: NDArray[np.float64] = np.clip(loudest - quietest, 0, band.most_db)
        return climb
