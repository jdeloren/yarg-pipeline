"""The single notes of a lead guitar, for the moments when it takes over."""

from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

from yarg_pipeline.transcription.notes import PlayedNote
from yarg_pipeline.transcription.strum import Strum


@dataclass(frozen=True)
class LeadLine:
    """The notes heard in a lead guitar, and when each moment that follows it starts and ends."""

    notes: tuple[PlayedNote, ...]
    moments: tuple[tuple[float, float], ...]
    sensitivity: float = 0.4
    together: float = 0.05

    # A note this far from those around it is an overtone, or another guitar.
    _FARTHEST: int = 12
    _AROUND_S: float = 1.0

    def over(self, strums: Sequence[Strum]) -> list[Strum]:
        """Return the strums with those in each moment replaced by the lead's notes."""
        kept = [strum for strum in strums if not self._is_followed(strum.start_s)]
        return sorted([*kept, *self._line()], key=lambda strum: strum.start_s)

    def _line(self) -> list[Strum]:
        """Return the strongest of the notes that start together, one after another."""
        sure = sorted(
            (note for note in self.notes if note.strength >= self.sensitivity and self._is_followed(note.start_s)),
            key=lambda note: -note.strength,
        )
        chosen: list[PlayedNote] = []
        for note in self._near(sure):
            if all(abs(note.start_s - other.start_s) >= self.together for other in chosen):
                chosen.append(note)
        return [Strum.of([note]) for note in chosen]

    def _near(self, notes: Sequence[PlayedNote]) -> list[PlayedNote]:
        """Return the notes that belong to the line, by the usual pitch around each."""
        starts = np.array([note.start_s for note in notes])
        pitches = np.array([note.pitch for note in notes])
        return [
            note
            for note in notes
            if abs(note.pitch - np.median(pitches[np.abs(starts - note.start_s) <= self._AROUND_S])) < self._FARTHEST
        ]

    def _is_followed(self, time_s: float) -> bool:
        """Return whether a time is in one of the moments."""
        return any(start_s <= time_s < end_s for start_s, end_s in self.moments)
