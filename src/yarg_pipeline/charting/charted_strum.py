"""A strum as it is charted: the lanes a player holds, when and for how long."""

from collections.abc import Iterable
from dataclasses import dataclass

from yarg_pipeline.midi import DIFFICULTY_BASE_PITCH, LANES_PER_DIFFICULTY, Note


@dataclass(frozen=True)
class ChartedStrum:
    """Lanes strummed together, 0 for green to 4 for orange, lowest first."""

    beat: float
    lanes: tuple[int, ...]
    length_beats: float

    @classmethod
    def of(cls, notes: Iterable[Note], difficulty: str) -> "list[ChartedStrum]":
        """Return the strums of one difficulty, in order."""
        base = DIFFICULTY_BASE_PITCH[difficulty]
        by_beat: dict[float, list[Note]] = {}
        for note in notes:
            if base <= note.pitch < base + LANES_PER_DIFFICULTY:
                by_beat.setdefault(note.beat, []).append(note)
        return [
            cls(beat, tuple(sorted(note.pitch - base for note in struck)), max(note.length_beats for note in struck))
            for beat, struck in sorted(by_beat.items())
        ]

    def notes(self, difficulty: str) -> list[Note]:
        """Return the strum as the notes that chart it in a difficulty."""
        base = DIFFICULTY_BASE_PITCH[difficulty]
        return [Note(self.beat, base + lane, self.length_beats) for lane in self.lanes]
