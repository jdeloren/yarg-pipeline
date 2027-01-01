"""Reads and rewrites the parts of a REAPER project that a chart depends on.

It works on the project's text, so everything it does not name (effects, colors, routing) survives.
"""

import re
from collections.abc import Callable, Iterable, Mapping, Sequence
from pathlib import Path
from typing import ClassVar
from uuid import uuid4

from yarg_pipeline.errors import PipelineError
from yarg_pipeline.midi import Note
from yarg_pipeline.reaper.midi_source import MidiSource
from yarg_pipeline.reaper.tempo_map import TempoMap, TempoPoint

_TRACK_NAME = re.compile(r'    NAME (?:"([^"]*)"|(\S+))$')


def track_name(line: str) -> str | None:
    """Return the name on a track's name line, or None for any other line."""
    match = _TRACK_NAME.match(line)
    if match is None:
        return None
    return match[1] if match[1] is not None else match[2]


class Project:
    """A REAPER project held as lines, changed in place."""

    _TRACK_START = "  <TRACK"
    _TRACK_END = "  >"
    _TEMPO_LINE = "  TEMPO "
    _ENVELOPE_START = "  <TEMPOENVEX"
    _ENVELOPE_END = "  >"
    _POSITION = "      POSITION "
    _LENGTH = "      LENGTH "
    _MIDI_SOURCE = "<SOURCE MIDI"
    _SOURCE_END = "      >"
    _TEMPO_POINT = re.compile(r"    PT (\S+) (\S+)(?: (\S+))?")
    _SQUARE_SHAPE = "1"
    _GUID = re.compile(r"\{[0-9A-Fa-f-]{36}\}")
    _ITEM_ID = re.compile(r" +IID ")
    _SOURCE_TYPES: ClassVar[Mapping[str, str]] = {".wav": "WAVE", ".flac": "FLAC"}
    _FOUR_FOUR = 4 + (4 << 16)
    # Text events this early set a track up, such as its name and drum mix; later ones belong to the old chart.
    _SETUP_BEATS = 4

    def __init__(self, text: str) -> None:
        """Read a project's text."""
        self._lines = text.splitlines()

    @property
    def text(self) -> str:
        """The project as REAPER reads it."""
        return "\n".join(self._lines) + "\n"

    @property
    def track_names(self) -> list[str]:
        """Every track's name, in order."""
        names = [
            track_name(line)
            for previous, line in zip(self._lines, self._lines[1:], strict=False)
            if previous.startswith(self._TRACK_START)
        ]
        return [name for name in names if name is not None]

    @property
    def tempo_map(self) -> TempoMap:
        """Every tempo change in the project."""
        points = [self._tempo_point(self._lines[index]) for index in self._tempo_point_lines()]
        if not points:
            tempo = next(line for line in self._lines if line.startswith(self._TEMPO_LINE))
            points = [TempoPoint(0.0, float(tempo.split()[1]))]
        return TempoMap(tuple(points))

    def replace_tempo(self, bpm: float) -> None:
        """Replace every tempo change with one 4/4 tempo."""
        old_points = set(self._tempo_point_lines())
        envelope = self._find(lambda line: line.startswith(self._ENVELOPE_START))
        envelope_end = None if envelope is None else self._find(lambda line: line == self._ENVELOPE_END, after=envelope)
        lines = []
        for index, line in enumerate(self._lines):
            if index == envelope_end:
                lines.append(f"    PT 0 {bpm:.6f} {self._SQUARE_SHAPE} {self._FOUR_FOUR}")
            if line.startswith(self._TEMPO_LINE):
                lines.append(f"{self._TEMPO_LINE}{bpm:.6f} 4 4")
            elif index not in old_points:
                lines.append(line)
        self._lines = lines

    def audio_positions_s(self, track: str) -> list[float]:
        """Return when each audio item on a track starts."""
        return [float(self._lines[index].split()[1]) for index in self._audio_position_lines(track)]

    def move_audio(self, track: str, positions_s: Iterable[float]) -> None:
        """Move a track's audio items to new start times, in order; items past the last time stay."""
        for index, position_s in zip(self._audio_position_lines(track), positions_s, strict=False):
            self._lines[index] = f"{self._POSITION}{position_s:.9f}"

    def add_audio_track(self, name: str, audio: Path, *, like: str) -> None:
        """Add a muted track that plays another file, otherwise a copy of the track it follows."""
        start, end = self._track_span(like)
        block = [
            self._retargeted(line, name, audio) for line in self._lines[start:end] if not self._ITEM_ID.match(line)
        ]
        text = "\n".join(block)
        for guid in set(self._GUID.findall(text)):
            text = text.replace(guid, f"{{{str(uuid4()).upper()}}}")
        self._lines[end:end] = text.splitlines()

    def replace_notes(self, track: str, notes: Iterable[Note], *, length_s: float) -> None:
        """Replace a track's notes and stretch its item to a length, keeping the track's setup events."""
        track_start, track_end = self._track_span(track)
        source = self._find(lambda line: line.strip() == self._MIDI_SOURCE, after=track_start, before=track_end)
        if source is None:
            raise PipelineError(f"{track} has no MIDI item")
        source_end = self._find(lambda line: line == self._SOURCE_END, after=source, before=track_end)
        block = MidiSource.parse(self._lines[source + 1 : source_end])
        self._lines[source + 1 : source_end] = block.lines_with(
            notes, end_beat=self.tempo_map.beat_at(length_s), keep_text_before_beat=self._SETUP_BEATS
        )
        length = max(index for index in range(track_start, source) if self._lines[index].startswith(self._LENGTH))
        self._lines[length] = f"{self._LENGTH}{length_s:.9f}"

    def _retargeted(self, line: str, name: str, audio: Path) -> str:
        """Return a track's line changed to name and play another file."""
        content = line.strip()
        indent = line[: len(line) - len(line.lstrip())]
        if content.startswith("NAME "):
            return f'{indent}NAME "{name}"'
        if content.startswith("FILE "):
            return f'{indent}FILE "{audio}"'
        if content.startswith("MUTESOLO "):
            return f"{indent}MUTESOLO 1 0 0"
        if self._is_audio_source(line):
            return f"{indent}<SOURCE {self._SOURCE_TYPES[audio.suffix.lower()]}"
        return line

    def _find(self, matches: Callable[[str], bool], *, after: int = 0, before: int | None = None) -> int | None:
        """Return the index of the first matching line in a range."""
        stop = len(self._lines) if before is None else before
        return next((index for index in range(after, stop) if matches(self._lines[index])), None)

    def _track_span(self, name: str) -> tuple[int, int]:
        """Return the indexes of a track's first line and the line after its last."""
        for index, line in enumerate(self._lines):
            if self._lines[index - 1].startswith(self._TRACK_START) and track_name(line) == name:
                end = self._find(lambda candidate: candidate == self._TRACK_END, after=index)
                return index - 1, len(self._lines) if end is None else end + 1
        raise PipelineError(f"the project has no {name} track")

    def _audio_position_lines(self, track: str) -> list[int]:
        """Return the index of each audio item's position on a track."""
        found = []
        position = None
        for index in range(*self._track_span(track)):
            line = self._lines[index]
            if line.startswith(self._POSITION):
                position = index
            elif position is not None and self._is_audio_source(line):
                found.append(position)
        return found

    def _tempo_point_lines(self) -> Sequence[int]:
        """Return the index of each tempo change."""
        start = self._find(lambda line: line.startswith(self._ENVELOPE_START))
        if start is None:
            return []
        end = self._find(lambda line: line == self._ENVELOPE_END, after=start)
        return [index for index in range(start, end or len(self._lines)) if self._TEMPO_POINT.match(self._lines[index])]

    def _tempo_point(self, line: str) -> TempoPoint:
        """Read one tempo change, refusing the gradual kind."""
        match = self._TEMPO_POINT.match(line)
        if match is None or match[3] != self._SQUARE_SHAPE:
            raise PipelineError("gradual tempo changes are not supported")
        return TempoPoint(float(match[1]), float(match[2]))

    def _is_audio_source(self, line: str) -> bool:
        """Return whether a line opens an audio file's block."""
        content = line.strip()
        return content.startswith("<SOURCE ") and content != self._MIDI_SOURCE
