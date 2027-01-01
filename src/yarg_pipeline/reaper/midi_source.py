"""The MIDI block inside a project's item."""

import re
from collections.abc import Callable, Container, Iterable, Sequence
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
    _ANY_EVENT: ClassVar[re.Pattern[str]] = re.compile(r"(\s*(?:<[Xx]|[Ee]m?)) (\d+)( .*)")
    _STATUS_LENGTH: ClassVar[int] = 2
    _SHORT_EVENT: ClassVar[re.Pattern[str]] = re.compile(r"\s*[Ee]m? (\d+) (.*)")

    @classmethod
    def note_beats(cls, lines: Sequence[str], pitches: Container[int]) -> list[float]:
        """Return the beats on which notes of any of these pitches start, in order."""
        beats: list[float] = []
        tick = 0
        for line in lines:
            if not (match := cls._ANY_EVENT.match(line)):
                continue
            tick += int(match[2])
            content = match[3].split()
            is_start = content[0].startswith("9") and content[2] != "00"
            if is_start and int(content[1], 16) in pitches and tick / TICKS_PER_BEAT not in beats[-1:]:
                beats.append(tick / TICKS_PER_BEAT)
        return beats

    @classmethod
    def notes(cls, lines: Sequence[str]) -> list[Note]:
        """Return a block's notes, in the order they end."""
        notes: list[Note] = []
        sounding: dict[int, tuple[int, int]] = {}
        tick = 0
        for line in lines:
            if not (match := cls._ANY_EVENT.match(line)):
                continue
            tick += int(match[2])
            kind, *values = match[3].split()
            if kind[0] not in "89" or len(kind) != cls._STATUS_LENGTH:
                continue
            pitch, velocity = (int(value, 16) for value in values[:2])
            if pitch in sounding:
                start, loudness = sounding.pop(pitch)
                notes.append(Note(start / TICKS_PER_BEAT, pitch, (tick - start) / TICKS_PER_BEAT, loudness))
            if kind[0] == "9" and velocity:
                sounding[pitch] = (tick, velocity)
        return notes

    @classmethod
    def last_beat(cls, lines: Sequence[str]) -> float:
        """Return the beat on which a block's last event falls."""
        return sum(int(match[2]) for match in map(cls._ANY_EVENT.match, lines) if match) / TICKS_PER_BEAT

    @classmethod
    def lasting(cls, lines: Sequence[str], end_beat: float) -> list[str]:
        """Return a block's lines with its end no sooner than a beat, and all else as it was."""
        missing = round((end_beat - cls.last_beat(lines)) * TICKS_PER_BEAT)
        last = max((index for index, line in enumerate(lines) if cls._SHORT_EVENT.match(line)), default=None)
        if missing <= 0 or last is None:
            return list(lines)
        match = cls._SHORT_EVENT.match(lines[last])
        assert match
        first, after = match.span(1)
        longer = f"{lines[last][:first]}{int(match[1]) + missing}{lines[last][after:]}"
        return [*lines[:last], longer, *lines[last + 1 :]]

    @classmethod
    def moved(cls, lines: Sequence[str], move: Callable[[float], float]) -> list[str]:
        """Return a block's lines with every event moved from its beat to another, none passing another."""
        moved: list[str] = []
        tick = new_tick = 0
        for line in lines:
            match = cls._ANY_EVENT.match(line)
            if match:
                tick += int(match[2])
                target = max(new_tick, round(move(tick / TICKS_PER_BEAT) * TICKS_PER_BEAT))
                moved.append(f"{match[1]} {target - new_tick}{match[3]}")
                new_tick = target
            else:
                moved.append(line)
        return moved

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

    def lines_with(
        self,
        notes: Iterable[Note],
        *,
        end_beat: float,
        keep_text_before_beat: float,
        lyrics: Iterable[tuple[float, str]] = (),
    ) -> list[str]:
        """Return the block's lines with only these notes and words, and the text events before a beat."""
        events = [event for event in self.text_events if event.tick < keep_text_before_beat * TICKS_PER_BEAT]
        for note in notes:
            events += MidiEvent.for_note(note)
        events += [MidiEvent.for_text(beat, text, is_lyric=True) for beat, text in lyrics]
        events.sort(key=lambda event: (event.tick, event.rank))
        last_tick = max([round(end_beat * TICKS_PER_BEAT), *(event.tick for event in events)])
        events.append(MidiEvent.end_of_item(last_tick))
        return [*self.settings_before, *MidiEvent.write(events), *self.settings_after]

    def lines_with_texts(
        self, texts: Iterable[tuple[float, str]], *, end_beat: float, keep: Container[str]
    ) -> list[str]:
        """Return the block's lines with only these text events, each on its beat, and any old ones to keep."""
        kept = [event for event in self.text_events if event.content.split()[-1] in keep]
        added = [MidiEvent.for_text(beat, text) for beat, text in texts]
        events = sorted([*kept, *added], key=lambda event: event.tick)
        events.append(MidiEvent.end_of_item(max(round(end_beat * TICKS_PER_BEAT), events[-1].tick)))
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
