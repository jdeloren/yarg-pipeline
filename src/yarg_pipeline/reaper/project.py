"""Reads and rewrites the parts of a REAPER project that a chart depends on.

It works on the project's text, so everything it does not name (effects, colors, routing) survives.
"""

import re
from collections.abc import Callable, Container, Iterable, Mapping, Sequence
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
    _MARKER = "  MARKER "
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

    def __init__(self, text: str, folder: Path = Path()) -> None:
        """Read a project's text. Files it names without a folder are in the one it was saved in."""
        self._lines = text.splitlines()
        self._folder = folder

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

    def audio_files(self, track: str) -> list[Path]:
        """Return the file each audio item on a track plays."""
        files = []
        for position in self._audio_position_lines(track):
            source = self._find(lambda line: line.strip().startswith("FILE "), after=position)
            if source is None:
                raise PipelineError(f"{track} has an item without a file")
            path = Path(self._lines[source].strip().removeprefix("FILE ").split('"')[1])
            files.append(path if path.is_absolute() else self._folder / path)
        return files

    def midi_lines(self, track: str) -> list[str]:
        """Return the lines of a track's MIDI block."""
        return self._lines[slice(*self._midi_span(track))]

    def audio_length_s(self, track: str) -> float:
        """Return how long a track's first audio item is."""
        return float(self._lines[self._audio_length_line(track)].split()[1])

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
            text = text.replace(guid, self._new_guid())
        self._lines[end:end] = text.splitlines()

    def add_song_track(self, name: str, audio: Path, *, length_s: float, after: str | None) -> None:
        """Add a track that plays a file from the start of the project, below another track or at the end."""
        kind = self._SOURCE_TYPES[audio.suffix.lower()]
        block = [
            f"{self._TRACK_START} {self._new_guid()}",
            f'    NAME "{name}"',
            "    MUTESOLO 0 0 0",
            f"    TRACKID {self._new_guid()}",
            "    <ITEM",
            f"{self._POSITION}0",
            f"{self._LENGTH}{length_s:.9f}",
            "      LOOP 0",
            f"      IGUID {self._new_guid()}",
            f'      NAME "{audio.name}"',
            f"      GUID {self._new_guid()}",
            f"      <SOURCE {kind}",
            f'        FILE "{audio}"',
            "      >",
            "    >",
            self._TRACK_END,
        ]
        at = len(self._lines) - 1 if after is None else self._track_span(after)[1]
        self._lines[at:at] = block

    def remove_track(self, track: str) -> None:
        """Take a track out."""
        del self._lines[slice(*self._track_span(track))]

    def remove_markers(self) -> None:
        """Take out every marker and region."""
        self._lines = [line for line in self._lines if not line.startswith(self._MARKER)]

    def move_files(self, track: str, files: Iterable[Path]) -> None:
        """Have a track's audio items play the same sounds from other places, in order."""
        for position, file in zip(self._audio_position_lines(track), files, strict=True):
            source = self._find(lambda line: line.strip().startswith("FILE "), after=position)
            assert source is not None
            line = self._lines[source]
            self._lines[source] = f'{line[: len(line) - len(line.lstrip())]}FILE "{file}"'

    def play_audio(self, track: str, audio: Path, *, is_muted: bool) -> None:
        """Make a track's audio items play another file, where the old one was."""
        start, end = self._track_span(track)
        self._lines[start:end] = [
            line if track_name(line) else self._retargeted(line, audio.name, audio, is_muted=is_muted)
            for line in self._lines[start:end]
        ]

    def replace_notes(
        self, track: str, notes: Iterable[Note], *, length_s: float, lyrics: Iterable[tuple[float, str]] = ()
    ) -> None:
        """Replace a track's notes and words, and stretch its item to a length, keeping the track's setup events."""
        start, end = self._midi_span(track)
        block = MidiSource.parse(self._lines[start:end])
        self._lines[start:end] = block.lines_with(
            notes, end_beat=self.tempo_map.beat_at(length_s), keep_text_before_beat=self._SETUP_BEATS, lyrics=lyrics
        )
        self._set_midi_length(track, length_s)

    def notes(self, track: str) -> list[Note]:
        """Return a track's notes."""
        return MidiSource.notes(self._lines[slice(*self._midi_span(track))])

    def add_notes(self, track: str, notes: Iterable[Note], *, instead_of: Container[int]) -> None:
        """Add notes to a track in place of those of some pitches, keeping everything else on it."""
        start, end = self._midi_span(track)
        lines = self._lines[start:end]
        kept = [note for note in MidiSource.notes(lines) if note.pitch not in instead_of]
        self._lines[start:end] = MidiSource.parse(lines).lines_with(
            [*kept, *notes], end_beat=MidiSource.last_beat(lines), keep_text_before_beat=float("inf")
        )

    def replace_texts(
        self, track: str, texts: Iterable[tuple[float, str]], *, length_s: float, keep: Container[str]
    ) -> None:
        """Replace a track's text events and stretch its item to a length, keeping the old texts named."""
        start, end = self._midi_span(track)
        block = MidiSource.parse(self._lines[start:end])
        self._lines[start:end] = block.lines_with_texts(texts, end_beat=self.tempo_map.beat_at(length_s), keep=keep)
        self._set_midi_length(track, length_s)

    def shorten_audio(self, track: str, length_s: float) -> None:
        """End a track's first audio item after a length, unless it is already over."""
        if length_s < self.audio_length_s(track):
            self._lines[self._audio_length_line(track)] = f"{self._LENGTH}{length_s:.9f}"

    def end_midi(self, track: str, length_s: float) -> None:
        """End a track's MIDI item after a length, leaving what is on it as it is."""
        start, end = self._midi_span(track)
        self._lines[start:end] = MidiSource.lasting(self._lines[start:end], self.tempo_map.beat_at(length_s))
        self._set_midi_length(track, length_s)

    @property
    def midi_tracks(self) -> list[str]:
        """The tracks that hold MIDI."""
        spans = {name: self._track_span(name) for name in self.track_names if name}
        return [name for name, span in spans.items() if self._MIDI_SOURCE in map(str.strip, self._lines[slice(*span)])]

    def note_beats(self, track: str, pitches: Container[int]) -> list[float]:
        """Return the beats on which a track's notes of these pitches start."""
        return MidiSource.note_beats(self._lines[slice(*self._midi_span(track))], pitches)

    def move_events(self, track: str, move: Callable[[float], float], *, length_s: float) -> None:
        """Move everything on a MIDI track from its beat to another, except the setup before the song."""
        start, end = self._midi_span(track)
        self._lines[start:end] = MidiSource.moved(
            self._lines[start:end], lambda beat: beat if beat < self._SETUP_BEATS else move(beat)
        )
        self._set_midi_length(track, length_s)

    def _midi_span(self, track: str) -> tuple[int, int]:
        """Return the indexes of the first line inside a track's MIDI block and the line that closes it."""
        track_start, track_end = self._track_span(track)
        source = self._find(lambda line: line.strip() == self._MIDI_SOURCE, after=track_start, before=track_end)
        if source is None:
            raise PipelineError(f"{track} has no MIDI item")
        source_end = self._find(lambda line: line == self._SOURCE_END, after=source, before=track_end)
        return source + 1, track_end if source_end is None else source_end

    def _set_midi_length(self, track: str, length_s: float) -> None:
        """Stretch a track's MIDI item to a length."""
        before = range(self._track_span(track)[0], self._midi_span(track)[0])
        length = max(index for index in before if self._lines[index].startswith(self._LENGTH))
        self._lines[length] = f"{self._LENGTH}{length_s:.9f}"

    @staticmethod
    def _new_guid() -> str:
        """Return an identity no other track or item has."""
        return f"{{{str(uuid4()).upper()}}}"

    def _retargeted(self, line: str, name: str, audio: Path, *, is_muted: bool = True) -> str:
        """Return a track's line changed to name and play another file."""
        content = line.strip()
        indent = line[: len(line) - len(line.lstrip())]
        if content.startswith("NAME "):
            return f'{indent}NAME "{name}"'
        if content.startswith("FILE "):
            return f'{indent}FILE "{audio}"'
        if content.startswith("MUTESOLO "):
            return f"{indent}MUTESOLO {int(is_muted)} 0 0"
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

    def _audio_length_line(self, track: str) -> int:
        """Return the index of the length of a track's first audio item."""
        position = self._audio_position_lines(track)[0]
        length = self._find(lambda line: line.startswith(self._LENGTH), after=position)
        if length is None:
            raise PipelineError(f"{track} has an item without a length")
        return length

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
