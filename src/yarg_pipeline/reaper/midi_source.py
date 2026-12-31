"""Reads and writes the MIDI block inside a project's item."""

import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from enum import IntEnum

from yarg_pipeline.midi import TICKS_PER_BEAT, Note

_TEXT_EVENT = re.compile(r"\s*<X (\d+) (.*)")
_SHORT_EVENT = re.compile(r"\s*[Ee]m? (\d+) (.*)")
_INDENT = " " * 8
_END_OF_ITEM = "b0 7b 00"


class _Rank(IntEnum):
    """The order of events that share a tick: a note ends before the next begins."""

    TEXT = 0
    NOTE_OFF = 1
    NOTE_ON = 2
    END = 3


@dataclass(frozen=True)
class _Event:
    """One MIDI event at its tick, with the lines of its payload if it is text."""

    tick: int
    rank: _Rank
    content: str
    payload: tuple[str, ...] = ()

    def lines(self, previous_tick: int) -> list[str]:
        """Return the event as REAPER writes it, timed from the event before."""
        delta = self.tick - previous_tick
        if self.rank is _Rank.TEXT:
            return [f"{_INDENT}<X {delta} {self.content}", *self.payload]
        return [f"{_INDENT}E {delta} {self.content}"]


@dataclass(frozen=True)
class MidiSource:
    """The text events of a MIDI block, and the settings on either side of its events."""

    settings_before: tuple[str, ...]
    text_events: tuple[_Event, ...]
    settings_after: tuple[str, ...]

    @classmethod
    def parse(cls, lines: Sequence[str]) -> "MidiSource":
        """Read the lines inside a `<SOURCE MIDI` block."""
        before: list[str] = []
        after: list[str] = []
        texts: list[_Event] = []
        tick = 0
        remaining = iter(lines)
        settings = before
        for line in remaining:
            if match := _TEXT_EVENT.match(line):
                tick += int(match[1])
                texts.append(_Event(tick, _Rank.TEXT, match[2], _payload(remaining)))
            elif match := _SHORT_EVENT.match(line):
                tick += int(match[1])
            else:
                settings.append(line)
                continue
            settings = after
        return cls(tuple(before), tuple(texts), tuple(after))

    def lines_with(self, notes: Iterable[Note], *, end_beat: float, keep_text_before_beat: float) -> list[str]:
        """Return the block's lines with only these notes, and the text events before a beat."""
        events = [event for event in self.text_events if event.tick < keep_text_before_beat * TICKS_PER_BEAT]
        for note in notes:
            events += _note_events(note)
        events.sort(key=lambda event: (event.tick, event.rank))
        last_tick = max([round(end_beat * TICKS_PER_BEAT), *(event.tick for event in events)])
        events.append(_Event(last_tick, _Rank.END, _END_OF_ITEM))
        return [*self.settings_before, *_event_lines(events), *self.settings_after]


def _payload(remaining: Iterable[str]) -> tuple[str, ...]:
    """Take a text event's lines up to and including its closing bracket."""
    taken = []
    for line in remaining:
        taken.append(line)
        if line.strip() == ">":
            break
    return tuple(taken)


def _note_events(note: Note) -> list[_Event]:
    """Return a note's start and end, at least a tick apart."""
    start = round(note.beat * TICKS_PER_BEAT)
    end = start + max(1, round(note.length_beats * TICKS_PER_BEAT))
    return [
        _Event(start, _Rank.NOTE_ON, f"90 {note.pitch:02x} {note.velocity:02x}"),
        _Event(end, _Rank.NOTE_OFF, f"80 {note.pitch:02x} 00"),
    ]


def _event_lines(events: Iterable[_Event]) -> list[str]:
    """Return ordered events as REAPER writes them."""
    lines: list[str] = []
    previous_tick = 0
    for event in events:
        lines += event.lines(previous_tick)
        previous_tick = event.tick
    return lines
