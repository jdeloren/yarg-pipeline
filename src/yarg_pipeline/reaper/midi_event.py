"""One event in a project's MIDI, as REAPER writes it."""

import base64
from collections.abc import Iterable
from dataclasses import dataclass
from enum import IntEnum
from typing import ClassVar

from yarg_pipeline.midi import TICKS_PER_BEAT, Note


class EventRank(IntEnum):
    """The order of events that share a tick: a note ends before the next begins."""

    TEXT = 0
    NOTE_OFF = 1
    NOTE_ON = 2
    END = 3


@dataclass(frozen=True)
class MidiEvent:
    """One MIDI event at its tick, with the lines of its payload if it is text."""

    tick: int
    rank: EventRank
    content: str
    payload: tuple[str, ...] = ()

    _INDENT: ClassVar[str] = " " * 8
    _END_OF_ITEM: ClassVar[str] = "b0 7b 00"
    _TEXT_META: ClassVar[bytes] = b"\xff\x01"

    @classmethod
    def for_note(cls, note: Note) -> "tuple[MidiEvent, MidiEvent]":
        """Return a note's start and end, at least a tick apart."""
        start = round(note.beat * TICKS_PER_BEAT)
        end = start + max(1, round(note.length_beats * TICKS_PER_BEAT))
        return (
            cls(start, EventRank.NOTE_ON, f"90 {note.pitch:02x} {note.velocity:02x}"),
            cls(end, EventRank.NOTE_OFF, f"80 {note.pitch:02x} 00"),
        )

    @classmethod
    def for_text(cls, beat: float, text: str) -> "MidiEvent":
        """Return a text event, such as `[music_start]`."""
        payload = base64.b64encode(cls._TEXT_META + text.encode()).decode("ascii")
        return cls(
            round(beat * TICKS_PER_BEAT),
            EventRank.TEXT,
            f"0 0 0 1 {text}",
            (f"{cls._INDENT}  {payload}", f"{cls._INDENT}>"),
        )

    @classmethod
    def end_of_item(cls, tick: int) -> "MidiEvent":
        """Return the event that closes an item."""
        return cls(tick, EventRank.END, cls._END_OF_ITEM)

    @staticmethod
    def write(events: Iterable["MidiEvent"]) -> list[str]:
        """Return ordered events as REAPER writes them, each timed from the one before."""
        lines: list[str] = []
        previous_tick = 0
        for event in events:
            lines += event.lines(previous_tick)
            previous_tick = event.tick
        return lines

    def lines(self, previous_tick: int) -> list[str]:
        """Return the event's own lines, timed from the event before."""
        delta = self.tick - previous_tick
        if self.rank is EventRank.TEXT:
            return [f"{self._INDENT}<X {delta} {self.content}", *self.payload]
        return [f"{self._INDENT}E {delta} {self.content}"]
