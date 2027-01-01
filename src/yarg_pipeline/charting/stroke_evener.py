"""Makes drum strokes that sound alike be charted alike."""

from collections.abc import Iterable, Sequence
from pathlib import Path

import numpy as np
import soundfile as sf
from numpy.typing import NDArray
from scipy.signal import butter, find_peaks, sosfiltfilt

from yarg_pipeline.charting.stroke import Stroke


class StrokeEvener:
    """Charts a stroke if it is about as loud as those around it, whichever stem it was separated into.

    A soft tom can end up in the hi-hat's stem or the snare's, where nothing looks for it. So the stems are
    heard together, in the range where drums sound and cymbals hardly do.
    """

    _BODY_HZ = (180, 1000)
    _STEP_S = 0.005
    _HIT_S = 0.05
    _BEFORE_S = (0.04, 0.005)
    # The start of a stroke: short, so that a loud one is not noticed before it begins.
    _ATTACK_S = 0.015
    _MIN_RISE_DB = 8
    _MIN_GAP_S = 0.1
    _SAME_STROKE_S = 0.07
    # What is around a stroke: this far each way, if there are enough to compare with.
    _AROUND_S = 5.0
    _FEWEST_AROUND = 4
    # A tom rings at one pitch once the stick's knock is over. A snare rattles.
    _RING_S = (0.04, 0.15)
    _RING_HZ = (180, 450)
    _RING_WIDTH_HZ = 14
    _MIN_RING_DB = -12
    _MAX_RING_FALL_DB = 27

    def __init__(self, stems: Iterable[Path], *, max_below_db: float) -> None:
        """Take the stems strokes may be in, and how much quieter than those around it a charted one may be."""
        self._audio, self._rate = self._mixed(stems)
        body = sosfiltfilt(butter(3, self._BODY_HZ, "band", fs=self._rate, output="sos"), self._audio)
        self._energy = np.concatenate([[0.0], np.cumsum(body**2)])
        self._max_below_db = max_below_db

    def evened(self, strokes: Sequence[Stroke]) -> list[Stroke]:
        """Return the strokes without the faint ones, and with the missing ones as loud as those around them."""
        known_s = np.array([stroke.time_s for stroke in strokes])
        levels = np.array([self._level_db(time_s) for time_s in known_s])
        kept = [
            stroke
            for stroke, level in zip(strokes, levels, strict=True)
            if (usual := self._usual_db(stroke.time_s, known_s, levels)) is None or level >= usual - self._max_below_db
        ]
        for time_s in self._struck_s():
            if len(known_s) and np.abs(known_s - time_s).min() < self._SAME_STROKE_S:
                continue
            usual = self._usual_db(time_s, known_s, levels)
            below_db = None if usual is None else usual - self._level_db(time_s)
            if below_db is not None and below_db <= self._max_below_db:
                kept.append(Stroke(time_s, float(min(1, 10 ** (-below_db / 20))), self._ring_hz(time_s)))
        return sorted(kept, key=lambda stroke: stroke.time_s)

    def _struck_s(self) -> list[float]:
        """Return when something is struck in any of the stems."""
        times = np.arange(self._BEFORE_S[0], len(self._audio) / self._rate - self._HIT_S, self._STEP_S)
        earliest, latest = self._BEFORE_S
        rise = self._power_db(times, times + self._ATTACK_S) - self._power_db(times - earliest, times - latest)
        peaks, _ = find_peaks(rise, height=self._MIN_RISE_DB, distance=int(self._MIN_GAP_S / self._STEP_S))
        return [float(time) for time in times[peaks]]

    def _usual_db(self, time_s: float, known_s: NDArray[np.float64], levels: NDArray[np.float64]) -> float | None:
        """Return how loud the strokes before or after a time usually are, if there are enough to tell.

        The quieter of the two counts, so that a loud chorus does not hide the strokes beside it.
        """
        after_s = known_s - time_s
        sides = [
            levels[(after_s >= start) & (after_s <= end)] for start, end in ((-self._AROUND_S, 0), (0, self._AROUND_S))
        ]
        usual = [float(np.median(side)) for side in sides if len(side) >= self._FEWEST_AROUND]
        return min(usual, default=None)

    def _level_db(self, time_s: float) -> float:
        """Return how loud a stroke gets near a time."""
        starts = time_s + np.arange(-self._SAME_STROKE_S / 2, self._SAME_STROKE_S / 2, self._STEP_S)
        return float(self._power_db(starts, starts + self._HIT_S).max())

    def _power_db(self, starts_s: NDArray[np.float64], ends_s: NDArray[np.float64]) -> NDArray[np.float64]:
        """Return how loud the drums are in each span."""
        last = len(self._energy) - 1
        starts, ends = (np.clip((edge * self._rate).astype(int), 0, last) for edge in (starts_s, ends_s))
        power = (self._energy[ends] - self._energy[starts]) / np.maximum(1, ends - starts)
        levels: NDArray[np.float64] = 10 * np.log10(power + 1e-12)
        return levels

    def _ring_hz(self, time_s: float) -> float | None:
        """Return the pitch a stroke rings at, or none if it rattles or dies at once."""
        start, end = (int((time_s + edge) * self._rate) for edge in self._RING_S)
        sound = self._audio[start:end]
        power = np.abs(np.fft.rfft(sound * np.hanning(len(sound)), 1 << 15)) ** 2
        heard = np.fft.rfftfreq(1 << 15, 1 / self._rate)
        could_ring = (heard > self._RING_HZ[0]) & (heard < self._RING_HZ[1])
        pitch = float(heard[could_ring][power[could_ring].argmax()])
        in_body = (heard > self._BODY_HZ[0]) & (heard < self._BODY_HZ[1])
        is_ring = np.abs(heard - pitch) < self._RING_WIDTH_HZ
        ring_db, rest_db = (10 * np.log10(power[part].sum() + 1e-12) for part in (is_ring, in_body & ~is_ring))
        # A Hann window keeps 3/8 of a steady tone's power, spread here over the padded spectrum.
        ring_level_db = ring_db - 10 * np.log10((1 << 14) * len(sound) * 3 / 8)
        is_tom = (
            ring_db - rest_db >= self._MIN_RING_DB and ring_level_db >= self._level_db(time_s) - self._MAX_RING_FALL_DB
        )
        return pitch if is_tom else None

    @staticmethod
    def _mixed(stems: Iterable[Path]) -> tuple[NDArray[np.float64], int]:
        """Return the stems played together in one channel, and their rate."""
        loaded = [sf.read(stem, always_2d=True, dtype="float32") for stem in stems]
        length = min(len(audio) for audio, _ in loaded)
        mixed: NDArray[np.float64] = np.sum([audio[:length].mean(1, dtype="float64") for audio, _ in loaded], axis=0)
        return mixed, loaded[0][1]
