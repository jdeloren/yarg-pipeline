"""How the light strums of a song are charted: the choice that sets how its strumming feels to play."""

from collections.abc import Sequence
from dataclasses import dataclass
from enum import StrEnum
from typing import ClassVar

import numpy as np

from yarg_pipeline.transcription.strum import Strum

Lanes = tuple[int, ...]


class LightStrums(StrEnum):
    """How a light strum of a three-note chord is charted."""

    FULL = "full"
    TWO_NOTES = "two_notes"


@dataclass(frozen=True)
class StrumFeel:
    """Charts light strums as chosen, throughout a song.

    One strum is hard to judge alone, so a strum is light if those at its place in the bar, in this bar and
    the ones near it, are hit at least `light_db` more softly than usual. The strumming then keeps one
    pattern. The first strum of a chord is always full, and a chord never becomes a single note.
    """

    light_strums: LightStrums = LightStrums.FULL
    light_db: float = 1.5

    _BEATS_PER_BAR: ClassVar[int] = 4
    _BARS_AROUND: ClassVar[int] = 4
    _SAME_PLACE_BEATS: ClassVar[float] = 0.05
    _FULL_CHORD: ClassVar[int] = 3

    def charted(self, strums: Sequence[Strum], beats: Sequence[float], frets: Sequence[Lanes]) -> list[Lanes]:
        """Return the lanes of each strum, those of light ones without their lowest."""
        if self.light_strums is LightStrums.FULL or not strums:
            return list(frets)
        befores = [None, *(strum.chord for strum in strums[:-1])]
        return [
            lanes[1:] if len(lanes) == self._FULL_CHORD and strum.chord == before and is_light else lanes
            for strum, before, lanes, is_light in zip(
                strums, befores, frets, self._are_light(strums, beats), strict=True
            )
        ]

    def _are_light(self, strums: Sequence[Strum], beats: Sequence[float]) -> list[bool]:
        """Return whether each strum is at a light place in the bar."""
        forces_db = np.array([strum.force_db for strum in strums])
        apart = np.abs(np.subtract.outer(np.asarray(beats), np.asarray(beats)))
        bar = self._BEATS_PER_BAR
        from_place = np.abs(apart - np.rint(apart / bar) * bar)
        are_alike = (from_place < self._SAME_PLACE_BEATS) & (apart < (self._BARS_AROUND + 0.5) * bar)
        return [bool(np.median(forces_db[alike]) <= -self.light_db) for alike in are_alike]
