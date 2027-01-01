"""Drops strums that were never struck, which a note detector hears when a ringing note swells."""

from collections.abc import Sequence
from dataclasses import replace
from pathlib import Path

import numpy as np
import soundfile as sf
from numpy.typing import NDArray
from scipy.signal import butter, sosfiltfilt

from yarg_pipeline.transcription.strum import Strum


class StrokeFilter:
    """Passes the strums at which a stem gets louder, in the body of the sound or the noise of the pick."""

    _FRAMES_PER_S = 200
    _BODY_HZ = (150, 1200)
    _PICK_HZ = (1500, 12000)
    # Noise is jumpier than the body of a note, so it has to climb further to count.
    _PICK_CLIMBS_FURTHER = 3
    # The sound just after a moment is compared with the sound just before it, past the edge of the stroke.
    _AFTER_FRAMES = 6
    _EDGE_FRAMES = 3
    _BEFORE_FRAMES = 7
    _EITHER_SIDE_FRAMES = 8
    _SILENCE_POWER = 1e-9

    def __init__(self, stem: Path, *, min_stroke_db: float) -> None:
        """Measure a stem, to pass strums that climb by enough. At 0 all pass."""
        self._min_stroke_db = min_stroke_db
        audio, rate = sf.read(stem, always_2d=True, dtype="float32")
        sound = audio.mean(1)
        self._body_db = self._climbs_db(sound, rate, self._BODY_HZ)
        self._pick_db = self._climbs_db(sound, rate, self._PICK_HZ)

    def passed(self, strums: Sequence[Strum]) -> list[Strum]:
        """Return the strums that were struck. One that was not lets the same notes before it ring on."""
        if not self._min_stroke_db:
            return list(strums)
        struck: list[Strum] = []
        for strum in strums:
            if not struck or self._is_struck(strum.start_s):
                struck.append(strum)
            elif set(strum.pitches) & set(struck[-1].pitches):
                struck[-1] = replace(struck[-1], end_s=max(struck[-1].end_s, strum.end_s))
        return struck

    def _is_struck(self, time_s: float) -> bool:
        """Return whether either part of the sound climbs enough around a time."""
        frame = round(time_s * self._FRAMES_PER_S)
        near = slice(max(0, frame - self._EITHER_SIDE_FRAMES), frame + self._EITHER_SIDE_FRAMES + 1)
        body, pick = self._body_db[near], self._pick_db[near]
        if not len(body):
            return True
        least = self._min_stroke_db
        return bool(body.max() >= least or pick.max() >= least * self._PICK_CLIMBS_FURTHER)

    def _climbs_db(self, sound: NDArray[np.float32], rate: int, band_hz: tuple[int, int]) -> NDArray[np.float64]:
        """Return how much louder one band is after each frame than before it."""
        band = butter(4, band_hz, "band", fs=rate, output="sos")
        energy = np.concatenate([[0.0], np.cumsum(sosfiltfilt(band, sound) ** 2)])
        frames = np.arange(len(sound) * self._FRAMES_PER_S // rate)

        def level_db(first: int, last: int) -> NDArray[np.float64]:
            edges = [
                np.clip(np.rint((frames + step) * rate / self._FRAMES_PER_S).astype(int), 0, len(sound))
                for step in (first, last)
            ]
            power: NDArray[np.float64] = (energy[edges[1]] - energy[edges[0]]) / np.maximum(edges[1] - edges[0], 1)
            return 10 * np.log10(np.maximum(power, 0) + self._SILENCE_POWER)

        return level_db(0, self._AFTER_FRAMES) - level_db(-self._EDGE_FRAMES - self._BEFORE_FRAMES, -self._EDGE_FRAMES)
