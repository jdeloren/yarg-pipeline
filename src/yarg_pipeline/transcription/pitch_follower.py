"""Follows the pitch of a low instrument through its sound."""

from collections.abc import Mapping
from itertools import pairwise
from typing import ClassVar, NamedTuple

import numpy as np
from numpy.typing import NDArray
from scipy.signal import resample_poly


class HeldPitch(NamedTuple):
    """A stretch of sound that stays on one pitch."""

    start_s: float
    end_s: float
    pitch: int


class PitchFollower:
    """Finds the one line of pitches that best explains a sound, which a brief blur or overtone cannot break."""

    _RATE = 4410
    _HOP = 44
    _WINDOW = 441
    _SPECTRUM_SIZE = 32768
    _PITCHES = range(26, 61)
    _A4_PITCH = 69
    _A4_HZ = 440.0
    # A pitch is as likely as its overtones are loud, less what sounds between them, which a lower note puts there.
    _OVERTONE_WEIGHTS: ClassVar[Mapping[float, float]] = {1: 1.0, 2: 0.8, 3: 0.5, 4: 0.3, 1.5: -0.6}
    _PEAK_WIDTH = 0.015
    # Two notes at once can share the overtones of a lower one that nobody plays, but not its own pitch.
    _LEAST_FUNDAMENTAL = 0.1
    # A low string's overtones are as loud as its pitch. Below this, sound without them is a rumble from elsewhere.
    _RUMBLE_HZ = 60
    _RUMBLE_SHARE = 1.0
    # A low string can have a little more energy in its pitch than in its overtones; a rumble has far more.
    _RUMBLE_TIMES = 2
    _LOUDEST_HZ = 500
    _USUAL_PERCENTILE = 75
    _SILENT_BELOW_USUAL_DB = 22
    _SILENT_DB = -20
    _SILENCE_LIKELIHOOD = 1.5
    # How many frames a new pitch must explain better before the line moves to it.
    _CHANGE_COST = 6
    _SHORTEST_S = 0.08
    _SETTLE_S = 0.03
    # The pitch of a string sags as it is let go, so only the first part of a note tells its pitch.
    _LISTEN_S = (0.1, 0.18)

    def __init__(self, audio: NDArray[np.float32], rate: int) -> None:
        """Take a sound of one channel."""
        self._audio = resample_poly(audio, self._RATE, rate)

    def held_pitches(self) -> list[HeldPitch]:
        """Return each pitch the sound settles on, in order, leaving out silence."""
        path = self._path()
        edges = [0, *(np.flatnonzero(np.diff(path)) + 1), len(path)]
        frame_s = self._HOP / self._RATE
        return [
            HeldPitch(float(first * frame_s), float(last * frame_s), self._PITCHES[path[first]])
            for first, last in pairwise(edges)
            if path[first] < len(self._PITCHES) and (last - first) * frame_s >= self._SHORTEST_S
        ]

    def _path(self) -> NDArray[np.int64]:
        """Return the likeliest pitch in each frame, as its place in the range; past the end means silence."""
        likelihoods = self._frame_likelihoods()
        best = likelihoods[0].copy()
        came_from = np.zeros(likelihoods.shape, dtype=np.int64)
        places = np.arange(likelihoods.shape[1])
        for frame, likelihood in enumerate(likelihoods[1:], start=1):
            leader = int(best.argmax())
            stays = best >= best[leader] - self._CHANGE_COST
            came_from[frame] = np.where(stays, places, leader)
            best = np.where(stays, best, best[leader] - self._CHANGE_COST) + likelihood
        path = np.zeros(len(likelihoods), dtype=np.int64)
        path[-1] = best.argmax()
        for frame in range(len(path) - 1, 0, -1):
            path[frame - 1] = came_from[frame, path[frame]]
        return path

    def _frame_likelihoods(self) -> NDArray[np.float64]:
        """Return how likely each pitch is in each frame, then how likely silence is."""
        padded = np.pad(self._audio, (self._WINDOW // 2, self._WINDOW))
        frames = np.lib.stride_tricks.sliding_window_view(padded, self._WINDOW)[:: self._HOP]
        frames = frames[: max(1, len(self._audio) // self._HOP)]
        size = self._SPECTRUM_SIZE // 8
        spectra = np.abs(np.fft.rfft(frames * np.hanning(self._WINDOW), size))
        heard = spectra[:, self._bin(self._RUMBLE_HZ, size) : self._bin(self._LOUDEST_HZ, size)]
        levels_db = 10 * np.log10((heard**2).sum(1) + np.finfo(float).tiny)
        usual_db = np.percentile(levels_db, self._USUAL_PERCENTILE)
        quiet_db = max(usual_db - self._SILENT_BELOW_USUAL_DB, self._SILENT_DB)
        pitches = np.maximum(self._likelihoods(spectra), 0)
        pitches /= np.maximum(pitches.max(1, keepdims=True), np.finfo(float).tiny)
        return np.column_stack([pitches, np.where(levels_db < quiet_db, self._SILENCE_LIKELIHOOD, 0)])

    def pitch_between(self, start_s: float, end_s: float) -> int:
        """Return the pitch of one note, measured more closely than the line of pitches can be."""
        return self._PITCHES[int(self._likelihoods(self._spectrum(start_s, end_s)[None])[0].argmax())]

    def is_rumble_between(self, start_s: float, end_s: float) -> bool:
        """Return whether most of a sound is too low to be a string, as when a drum roll leaks into a stem."""
        energy = self._spectrum(start_s, end_s) ** 2
        rumble_end, highest = (self._bin(hz, self._SPECTRUM_SIZE) for hz in (self._RUMBLE_HZ, self._LOUDEST_HZ))
        return bool(energy[:rumble_end].sum() > self._RUMBLE_TIMES * energy[rumble_end:highest].sum())

    def _spectrum(self, start_s: float, end_s: float) -> NDArray[np.float64]:
        """Return the spectrum of a note once its stroke has passed."""
        shortest_s, longest_s = self._LISTEN_S
        listened_s = min(max(end_s - start_s - self._SETTLE_S, shortest_s), longest_s)
        first = min(int((start_s + self._SETTLE_S) * self._RATE), len(self._audio) - 1)
        sound = self._audio[first : first + int(listened_s * self._RATE)]
        spectrum: NDArray[np.float64] = np.abs(np.fft.rfft(sound * np.hanning(len(sound)), self._SPECTRUM_SIZE))
        return spectrum

    def _likelihoods(self, spectra: NDArray[np.float64]) -> NDArray[np.float64]:
        """Return how well each pitch explains each spectrum."""
        return np.column_stack([self._likelihood(spectra, pitch) for pitch in self._PITCHES])

    def _likelihood(self, spectra: NDArray[np.float64], pitch: int) -> NDArray[np.float64]:
        """Return how well one pitch explains each spectrum."""
        pitch_hz = self._A4_HZ * 2 ** ((pitch - self._A4_PITCH) / 12)
        peaks = {times: self._peaks(spectra, pitch_hz * times) for times in self._OVERTONE_WEIGHTS}
        is_missing = peaks[1] < self._LEAST_FUNDAMENTAL * peaks[2]
        if pitch_hz < self._RUMBLE_HZ:
            peaks[1] = np.minimum(peaks[1], self._RUMBLE_SHARE * np.maximum(peaks[2], peaks[3]))
        weighted = [weight * peaks[times] for times, weight in self._OVERTONE_WEIGHTS.items()]
        return np.where(is_missing, 0, np.sum(weighted, axis=0, dtype=np.float64))

    def _peaks(self, spectra: NDArray[np.float64], frequency_hz: float) -> NDArray[np.float64]:
        """Return the loudest sound close to a frequency in each spectrum."""
        size = (spectra.shape[1] - 1) * 2
        lowest, highest = (self._bin(frequency_hz * (1 + side * self._PEAK_WIDTH), size) for side in (-1, 1))
        loudest: NDArray[np.float64] = spectra[:, lowest : highest + 1].max(1)
        return loudest

    def _bin(self, frequency_hz: float, size: int) -> int:
        """Return where a frequency falls in a spectrum."""
        return int(frequency_hz * size / self._RATE)
