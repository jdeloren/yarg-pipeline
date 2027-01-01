"""A vocal part: the notes a singer sings, and the words on them."""

from dataclasses import dataclass, replace
from itertools import groupby
from typing import ClassVar

from yarg_pipeline.charting.grid import Grid
from yarg_pipeline.midi import Note
from yarg_pipeline.reaper.tempo_map import TempoMap


@dataclass(frozen=True)
class SungNote:
    """One pitch held, with its syllable, or `+` if it carries on the one before. A line is a phrase."""

    start_s: float
    end_s: float
    pitch: int
    text: str
    line: int


@dataclass(frozen=True)
class VocalPart:
    """Sung notes in order of time."""

    sung: tuple[SungNote, ...]

    _PHRASE_PITCH: ClassVar[int] = 105
    _LOWEST: ClassVar[int] = 36
    _HIGHEST: ClassVar[int] = 84

    def __len__(self) -> int:
        """Return how many notes there are."""
        return len(self.sung)

    @property
    def end_s(self) -> float:
        """When the last note stops."""
        return max(note.end_s for note in self.sung)

    def delayed(self, seconds: float) -> "VocalPart":
        """Return the part starting later."""
        moved = (replace(note, start_s=note.start_s + seconds, end_s=note.end_s + seconds) for note in self.sung)
        return VocalPart(tuple(moved))

    def until(self, end_s: float) -> "VocalPart":
        """Return the part without anything after a time."""
        return VocalPart(tuple(replace(n, end_s=min(n.end_s, end_s)) for n in self.sung if n.start_s < end_s))

    def snapped(self, tempo_map: TempoMap, grid: Grid) -> "VocalPart":  # noqa: ARG002
        """Return the part as it is: a voice is followed where it sings, not where the beat falls."""
        return self

    def notes(self, tempo_map: TempoMap) -> list[Note]:
        """Return the part as notes, with a marker over each phrase."""
        phrases = [list(line) for _, line in groupby(self.sung, key=lambda note: note.line)]
        spans = [(phrase[0].start_s, phrase[-1].end_s, self._PHRASE_PITCH) for phrase in phrases]
        spans += [(note.start_s, note.end_s, self._in_range(note.pitch)) for note in self.sung]
        return [
            Note(tempo_map.beat_at(start_s), pitch, tempo_map.beat_at(end_s) - tempo_map.beat_at(start_s))
            for start_s, end_s, pitch in spans
        ]

    def lyrics(self, tempo_map: TempoMap) -> list[tuple[float, str]]:
        """Return each note's text on its beat."""
        return [(tempo_map.beat_at(note.start_s), note.text) for note in self.sung]

    def _in_range(self, pitch: int) -> int:
        """Return a pitch moved by octaves to where a vocal note can be charted."""
        while pitch < self._LOWEST:
            pitch += 12
        while pitch > self._HIGHEST:
            pitch -= 12
        return pitch
