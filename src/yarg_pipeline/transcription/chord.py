"""A chord: the pitches that keep sounding together while it is strummed."""

from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

OCTAVE = 12
# A pitch this loud, against the loudest, is surely a string; one below the other is not heard at all.
LOUD_SHARE = 0.7
HEARD_SHARE = 0.3
# Semitones from a string to its own overtones.
OVERTONES = (12, 19, 24, 28, 31)


def strings_in(profile: NDArray[np.float64]) -> list[int]:
    """Return the pitches played, from how strongly each sounds, leaving out overtones of louder strings."""
    loudest = profile.max()
    heard = [int(pitch) for pitch in np.flatnonzero(profile > HEARD_SHARE * loudest)]
    return [
        pitch
        for pitch in heard
        if not any(pitch - low in OVERTONES and profile[low] >= profile[pitch] for low in heard)
        or ((pitch - heard[0]) % OCTAVE and profile[pitch] >= LOUD_SHARE * loudest)
    ]


@dataclass(frozen=True)
class Chord:
    """A chord's root, and how many semitones above it each other pitch sounds.

    The root is the lowest of its loudest pitches, which an open string ringing below does not change.
    """

    root: int
    intervals: tuple[int, ...]
