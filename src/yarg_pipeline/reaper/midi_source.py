"""The MIDI block inside a project's item."""

import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from typing import ClassVar

from yarg_pipeline.midi import TICKS_PER_BEAT, Note
from yarg_pipeline.reaper.midi_event import EventRank, MidiEvent


@dataclass(frozen=True)
class MidiSource:
    """The text events of a MIDI block, and the settings on either side of its events."""

    settings_before: tuple[str, ...]
    text_events: tuple[MidiEvent, ...]
    settings_after: tuple[str, ...]

    _TEXT_EVENT: ClassVar[re.Pattern[str]] = re.compile(r"\s*<X (\d+) (.*)")
    _SHORT_EVENT: ClassVar[re.Pattern[str]] = re.compile(r"\s*[Ee]m? (\d+) (.*)")

    @classmethod
    def parse(cls, lines: Sequence[str]) -> "MidiSource":
        """Read the lines inside a `<SOURCE MIDI` block."""
        before: list[str] = []
        after: list[str] = []
        texts: list[MidiEvent] = []
        tick = 0
        remaining = iter(lines)
        settings = before
        for line in remaining:
            if match := cls._TEXT_EVENT.match(line):
                tick += int(match[1])
                texts.append(MidiEvent(tick, EventRank.TEXT, match[2], cls._payload(remaining)))
            elif match := cls._SHORT_EVENT.match(line):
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
            events += MidiEvent.for_note(note)
        events.sort(key=lambda event: (event.tick, event.rank))
        last_tick = max([round(end_beat * TICKS_PER_BEAT), *(event.tick for event in events)])
        events.append(MidiEvent.end_of_item(last_tick))
        return [*self.settings_before, *MidiEvent.write(events), *self.settings_after]

    @staticmethod
    def _payload(remaining: Iterable[str]) -> tuple[str, ...]:
        """Take a text event's lines up to and including its closing bracket."""
        taken = []
        for line in remaining:
            taken.append(line)
            if line.strip() == ">":
                break
        return tuple(taken)
