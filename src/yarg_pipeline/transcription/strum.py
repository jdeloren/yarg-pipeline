"""One strum: the notes an instrument plays at once."""

from collections.abc import Sequence
from dataclasses import dataclass, replace

from yarg_pipeline.transcription.chord import OCTAVE, Chord
from yarg_pipeline.transcription.notes import PlayedNote

MINOR_THIRD = 3
MAJOR_THIRD = 4
FIFTH = 7


@dataclass(frozen=True)
class Strum:
    """Pitches struck together, lowest first, with the strength of the strongest from 0 to 1.

    `chord` is the chord it is part of, or None for a strum of a riff. `force_db` is how much harder it is
    hit than is usual around it.
    """

    start_s: float
    end_s: float
    pitches: tuple[int, ...]
    strength: float
    chord: Chord | None = None
    force_db: float = 0.0

    @classmethod
    def of(cls, notes: Sequence[PlayedNote]) -> "Strum":
        """Return notes as one strum, starting with the first."""
        pitches = tuple(sorted({note.pitch for note in notes}))
        return cls(notes[0].start_s, max(note.end_s for note in notes), pitches, max(note.strength for note in notes))

    @property
    def root(self) -> int:
        """The lowest pitch."""
        return self.pitches[0]

    @property
    def is_power_chord(self) -> bool:
        """Whether the strum is a root and its fifth, with or without octaves."""
        return {(pitch - self.root) % OCTAVE for pitch in self.pitches} == {0, FIFTH}

    def with_fifth(self) -> "Strum":
        """Return the strum with the fifth above its root."""
        return replace(self, pitches=tuple(sorted({*self.pitches, self.root + FIFTH})))

    def without_fifth(self) -> "Strum":
        """Return the strum without any fifth above its root."""
        return replace(self, pitches=tuple(pitch for pitch in self.pitches if (pitch - self.root) % OCTAVE != FIFTH))
