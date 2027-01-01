"""Writes a project's charted tracks as one MIDI file."""

import base64
import re
from collections.abc import Iterable, Mapping, Sequence
from pathlib import Path
from typing import ClassVar

import mido

from yarg_pipeline.midi import TICKS_PER_BEAT
from yarg_pipeline.reaper.tempo_map import TempoMap


class MidiExport:
    """A MIDI file made from MIDI blocks of a project, one track for each, after a track of tempos."""

    _TRACKS_TOGETHER = 1
    _EVENT: ClassVar[re.Pattern[str]] = re.compile(r"\s*(<X|[Ee]m?) (\d+) (.*)")
    _TEXT_START: ClassVar[str] = "<X"
    _END_OF_ITEM: ClassVar[str] = "b0 7b"
    _TRACK_NAME_KIND: ClassVar[int] = 3
    _TEXT_KINDS: ClassVar[Mapping[int, str]] = {1: "text", 5: "lyrics"}

    def __init__(self, tempo_map: TempoMap) -> None:
        """Start a file with a project's tempos, in 4/4."""
        self._file = mido.MidiFile(type=self._TRACKS_TOGETHER, ticks_per_beat=TICKS_PER_BEAT)
        events = [(0, mido.MetaMessage("time_signature", numerator=4, denominator=4))]
        for point in tempo_map.points:
            tick = round(tempo_map.beat_at(point.time_s) * TICKS_PER_BEAT)
            events.append((tick, mido.MetaMessage("set_tempo", tempo=mido.bpm2tempo(point.bpm))))
        self._add("TEMPO TRACK", events)

    def add(self, name: str, block: Sequence[str], *, end_beat: float) -> None:
        """Add a track from the lines of a project's MIDI block. What starts past the end of its item is left out."""
        end = round(end_beat * TICKS_PER_BEAT)
        events: list[tuple[int, mido.Message | mido.MetaMessage]] = []
        held: set[int] = set()
        tick = 0
        for index, line in enumerate(block):
            if not (match := self._EVENT.match(line)):
                continue
            tick += int(match[2])
            if match[1] == self._TEXT_START:
                message = self._text(block[index + 1 :]) if tick <= end else None
                events += [(tick, message)] if message else []
            elif not match[3].startswith(self._END_OF_ITEM):
                message = mido.Message.from_bytes(bytes.fromhex("".join(match[3].split()[:3])))
                if self._starts_note(message):
                    if tick >= end:
                        continue
                    held.add(message.note)
                elif message.note not in held:
                    continue
                else:
                    held.discard(message.note)
                events.append((min(tick, end), message))
        self._add(name, events, end=end)

    def save(self, target: Path) -> None:
        """Write the file."""
        self._file.save(target)

    @staticmethod
    def _starts_note(message: mido.Message) -> bool:
        """Return whether a message starts a note, not ends one."""
        return bool(message.type == "note_on" and message.velocity)

    def _text(self, following: Iterable[str]) -> mido.MetaMessage | None:
        """Return the text or word in the lines after its start, or nothing for a track's name."""
        encoded = ""
        for line in following:
            if line.strip() == ">":
                break
            encoded += line.strip()
        _, kind, *content = base64.b64decode(encoded)
        if kind == self._TRACK_NAME_KIND:
            return None
        # The file holds plain bytes, so this keeps them as they are.
        return mido.MetaMessage(self._TEXT_KINDS.get(kind, "text"), text=bytes(content).decode("latin-1"))

    def _add(self, name: str, events: Iterable[tuple[int, mido.Message | mido.MetaMessage]], *, end: int = 0) -> None:
        """Add a track of events, each at its tick."""
        track = mido.MidiTrack([mido.MetaMessage("track_name", name=name)])
        previous = 0
        for tick, message in events:
            track.append(message.copy(time=tick - previous))
            previous = tick
        track.append(mido.MetaMessage("end_of_track", time=max(0, end - previous)))
        self._file.tracks.append(track)
