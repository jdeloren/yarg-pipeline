"""Where a song gives energy, lets the drummer use it, and has its solos."""

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import ClassVar

from yarg_pipeline.midi import Note


@dataclass(frozen=True, order=True)
class Span:
    """A stretch of beats, its end not included."""

    start: float
    end: float

    @property
    def length(self) -> float:
        """How many beats it lasts."""
        return self.end - self.start

    def overlaps(self, other: "Span", *, gap: float = 0) -> bool:
        """Return whether another span shares a beat with this one, or comes closer than a gap."""
        return self.start < other.end + gap and other.start < self.end + gap


@dataclass(frozen=True)
class EnergyPlan:
    """The spans of every part, by track. Those in `band_wide` are on each of the band's parts alike."""

    phrases: Mapping[str, tuple[Span, ...]]
    band_wide: tuple[Span, ...] = ()
    solos: Mapping[str, tuple[Span, ...]] = field(default_factory=dict)
    fills: tuple[Span, ...] = ()

    ENERGY_PITCH: ClassVar[int] = 116
    SOLO_PITCH: ClassVar[int] = 103
    FILL_PITCHES: ClassVar[range] = range(120, 125)

    def energy_notes(self, track: str) -> list[Note]:
        """Return the markers of a part's energy."""
        return [Note(span.start, self.ENERGY_PITCH, span.length) for span in self.phrases[track]]

    def solo_notes(self, track: str) -> list[Note]:
        """Return the markers of a part's solos."""
        return [Note(span.start, self.SOLO_PITCH, span.length) for span in self.solos.get(track, ())]

    def fill_notes(self) -> list[Note]:
        """Return the markers of the drum fills, one in each lane."""
        return [Note(span.start, pitch, span.length) for span in self.fills for pitch in self.FILL_PITCHES]
