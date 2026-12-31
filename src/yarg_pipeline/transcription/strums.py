"""Gathers notes into strums, and tells power chords from lone notes."""

from collections.abc import Iterable, Iterator, Sequence
from dataclasses import dataclass, replace
from pathlib import Path

import numpy as np
import soundfile as sf
from numpy.typing import NDArray

from yarg_pipeline.transcription.notes import PlayedNote

FIFTH = 7
OCTAVE = 12

_TOGETHER_S = 0.05
_A4_PITCH, _A4_HZ = 69, 440.0
# The part of a strum that is listened to, past the noise of the pick.
_SETTLE_S = 0.02
_LISTEN_S = 0.15
_SHORTEST_LISTEN_S = 0.05
_SPECTRUM_SIZE = 65536
# A lone string sounds only at whole multiples of its pitch. A fifth adds its own, at 1.5 and 4.5 times.
_FIFTH_OVERTONES = (1, 3)
_CLEAR_OVERTONE_DB = 10.0
_PEAK_WIDTH = 0.012
_SURROUNDINGS = (0.03, 0.22)


@dataclass(frozen=True)
class Strum:
    """Pitches struck together, lowest first, with the strength of the strongest from 0 to 1."""

    start_s: float
    end_s: float
    pitches: tuple[int, ...]
    strength: float

    @property
    def is_power_chord(self) -> bool:
        """Whether the strum is a root and its fifth, with or without octaves."""
        return {(pitch - self.pitches[0]) % OCTAVE for pitch in self.pitches} == {0, FIFTH}


def hear_strums(stem: Path, notes: Iterable[PlayedNote]) -> list[Strum]:
    """Return a stem's notes as strums, each with a fifth only if its overtones show one.

    A note detector misses some fifths, and takes others from the overtones of a lone string.
    """
    audio, rate = sf.read(stem, always_2d=True, dtype="float32")
    mono = audio.mean(1)
    return [
        _with_fifth(strum) if _sounds_fifth(mono, rate, strum) else _without_fifth(strum) for strum in _gathered(notes)
    ]


def _gathered(notes: Iterable[PlayedNote]) -> Iterator[Strum]:
    """Yield notes that start together as one strum."""
    group: list[PlayedNote] = []
    for note in sorted(notes, key=lambda note: note.start_s):
        if group and note.start_s - group[0].start_s >= _TOGETHER_S:
            yield _strum(group)
            group = []
        group.append(note)
    if group:
        yield _strum(group)


def _strum(notes: Sequence[PlayedNote]) -> Strum:
    """Return notes as one strum."""
    pitches = tuple(sorted({note.pitch for note in notes}))
    return Strum(notes[0].start_s, max(note.end_s for note in notes), pitches, max(note.strength for note in notes))


def _with_fifth(strum: Strum) -> Strum:
    """Return a strum with the fifth above its lowest pitch."""
    return replace(strum, pitches=tuple(sorted({*strum.pitches, strum.pitches[0] + FIFTH})))


def _without_fifth(strum: Strum) -> Strum:
    """Return a strum without any fifth above its lowest pitch."""
    root = strum.pitches[0]
    return replace(strum, pitches=tuple(pitch for pitch in strum.pitches if (pitch - root) % OCTAVE != FIFTH))


def _sounds_fifth(audio: NDArray[np.float32], rate: int, strum: Strum) -> bool:
    """Return whether the overtones of a fifth stand out in a strum."""
    start = int((strum.start_s + _SETTLE_S) * rate)
    sound = audio[start : start + int(_LISTEN_S * rate)]
    if len(sound) < _SHORTEST_LISTEN_S * rate:
        return False
    spectrum = np.abs(np.fft.rfft(sound * np.hanning(len(sound)), _SPECTRUM_SIZE))
    frequencies = np.fft.rfftfreq(_SPECTRUM_SIZE, 1 / rate)
    fifth_hz = _A4_HZ * 2 ** ((strum.pitches[0] + FIFTH - _A4_PITCH) / 12)
    return all(
        _height_db(spectrum, frequencies, fifth_hz * overtone) >= _CLEAR_OVERTONE_DB for overtone in _FIFTH_OVERTONES
    )


def _height_db(spectrum: NDArray[np.float64], frequencies: NDArray[np.float64], pitch_hz: float) -> float:
    """Return how far a pitch stands above the sound around it."""
    distance = np.abs(frequencies / pitch_hz - 1)
    nearest, furthest = _SURROUNDINGS
    peak = spectrum[distance < _PEAK_WIDTH].max()
    around = np.median(spectrum[(distance > nearest) & (distance < furthest)])
    return float(20 * np.log10(peak / around)) if peak > 0 < around else 0.0
