"""The MIDI facts that charts, REAPER projects and song folders share."""

from collections.abc import Iterable
from dataclasses import dataclass, replace

TICKS_PER_BEAT = 480
# Notes this many ticks apart or closer are played without a strum.
HOPO_TICKS = 170

# The first of the five playable pitches in each difficulty.
DIFFICULTY_BASE_PITCH = {"easy": 60, "medium": 72, "hard": 84, "expert": 96}
LANES_PER_DIFFICULTY = 5


@dataclass(frozen=True)
class Note:
    """One note, placed and measured in beats from the start of the project."""

    beat: float
    pitch: int
    length_beats: float = 1 / 8
    velocity: int = 96


def without_overlaps(notes: Iterable[Note]) -> list[Note]:
    """Return the notes in order, each shortened to end before the next of its pitch."""
    shortened = []
    next_start: dict[int, float] = {}
    for note in sorted(notes, key=lambda n: -n.beat):
        room = next_start.get(note.pitch, float("inf")) - note.beat
        shortened.append(replace(note, length_beats=min(note.length_beats, room)))
        next_start[note.pitch] = note.beat
    return sorted(shortened, key=lambda n: (n.beat, n.pitch))
