"""Hears when strings are struck, going by how suddenly their sound gets louder."""

from collections.abc import Sequence
from dataclasses import replace
from itertools import pairwise
from pathlib import Path

import numpy as np
import soundfile as sf
from numpy.typing import NDArray
from scipy.signal import butter, find_peaks, sosfiltfilt

from yarg_pipeline.transcription.strum import Strum


class AttackListener:
    """Times strums by the sound itself: a note detector hears which strings sound, but not exactly when.

    An attack is how far the sound climbs at a moment, in dB, added up over ranges of pitch. One more
    range can be heard that holds only the noise of the pick, as a light or muted strum makes little else.
    """

    _STRINGS_HZ = ((100, 300), (300, 800), (800, 2000), (2000, 7000))
    _PICK_HZ = (7000, 15000)
    _FRAMES_PER_S = 400
    _MOST_DB = 15
    # The sound in the 20 ms after a moment is compared with that in the 20 ms before it, less the edge between.
    _AFTER_FRAMES = (0, 8)
    _BEFORE_FRAMES = (-10, -2)
    _SILENCE_POWER = 1e-8
    _CLOSEST_S = 0.045
    _LEAST_RISE_DB = 3
    # A strum is at the strongest attack this close to where the detector heard it.
    _REACH_S = 0.05
    # An attack the detector missed is a strum of the chord before it if it is this strong.
    _MISSED_DB = 20
    _MISSED_STRENGTH = 0.45
    _STILL_RINGING_S = 0.7

    def __init__(self, stem: Path, *, min_attack_db: float, hears_picks: bool = False) -> None:
        """Measure a stem, and take how strong an attack must be and whether the noise of the pick counts."""
        self._min_attack_db = min_attack_db
        audio, rate = sf.read(stem, always_2d=True, dtype="float32")
        sound = audio.mean(1)
        bands_hz = (*self._STRINGS_HZ, self._PICK_HZ) if hears_picks else self._STRINGS_HZ
        self._attack_db = np.sum([self._climb_db(sound, rate, band_hz) for band_hz in bands_hz], axis=0)

    def timed(self, strums: Sequence[Strum]) -> list[Strum]:
        """Return the strums with an attack of their own, each moved to it."""
        timed: dict[int, Strum] = {}
        peaks = self._peaks(self._min_attack_db)
        for strum in strums:
            near = peaks[np.abs(peaks / self._FRAMES_PER_S - strum.start_s) <= self._REACH_S]
            if not len(near):
                continue
            peak = int(near[self._attack_db[near].argmax()])
            if peak not in timed or strum.strength > timed[peak].strength:
                timed[peak] = replace(strum, start_s=peak / self._FRAMES_PER_S)
        return [timed[peak] for peak in sorted(timed)]

    def completed(self, strums: Sequence[Strum], fastest_picking_s: float) -> list[Strum]:
        """Return the strums of chords with those the detector missed, each the chord ringing at the time."""
        found = list(strums)
        for peak in self._peaks(self._MISSED_DB):
            time_s = peak / self._FRAMES_PER_S
            before = max((strum for strum in found if strum.start_s < time_s), key=lambda s: s.start_s, default=None)
            is_new = all(abs(strum.start_s - time_s) >= fastest_picking_s for strum in found)
            if before and before.chord and is_new and time_s - before.start_s <= self._STILL_RINGING_S:
                found.append(replace(before, start_s=time_s, strength=self._MISSED_STRENGTH))
        found.sort(key=lambda strum: strum.start_s)
        return [
            replace(strum, end_s=max(strum.start_s + self._CLOSEST_S, min(strum.end_s, after.start_s)))
            for strum, after in pairwise(found)
        ] + found[-1:]

    def _peaks(self, least_db: float) -> NDArray[np.int64]:
        """Return the frames at which the sound climbs the most."""
        distance = round(self._CLOSEST_S * self._FRAMES_PER_S)
        peaks, _ = find_peaks(self._attack_db, height=least_db, distance=distance, prominence=self._LEAST_RISE_DB)
        return np.asarray(peaks, dtype=np.int64)

    def _climb_db(self, sound: NDArray[np.float32], rate: int, band_hz: tuple[int, int]) -> NDArray[np.float64]:
        """Return how far one range of pitch climbs at each frame."""
        band = butter(3, band_hz, "band", fs=rate, output="sos")
        energy = np.concatenate([[0.0], np.cumsum(sosfiltfilt(band, sound) ** 2)])
        frames = np.arange(len(sound) * self._FRAMES_PER_S // rate)
        (after, before) = (
            self._power(energy, frames, rate, span) for span in (self._AFTER_FRAMES, self._BEFORE_FRAMES)
        )
        climb: NDArray[np.float64] = 10 * np.log10((after + self._SILENCE_POWER) / (before + self._SILENCE_POWER))
        return np.clip(climb, 0, self._MOST_DB)

    def _power(
        self, energy: NDArray[np.float64], frames: NDArray[np.int64], rate: int, span: tuple[int, int]
    ) -> NDArray[np.float64]:
        """Return the mean power of a span of frames around each frame, from the energy so far at each sample."""
        first, last = (np.clip((frames + step) * rate // self._FRAMES_PER_S, 0, len(energy) - 1) for step in span)
        power: NDArray[np.float64] = np.maximum(energy[last] - energy[first], 0) / np.maximum(last - first, 1)
        return power
