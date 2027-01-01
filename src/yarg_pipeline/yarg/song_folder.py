"""A finished song folder: its chart, its details and its audio."""

import configparser
from collections.abc import Iterator, Mapping
from dataclasses import dataclass
from pathlib import Path

import mido

from yarg_pipeline.errors import PipelineError
from yarg_pipeline.midi import DIFFICULTY_BASE_PITCH, LANES_PER_DIFFICULTY

NoteCounts = Mapping[str, int]


@dataclass(frozen=True)
class SongReport:
    """How many notes each part has by difficulty, and what is wrong with the folder."""

    note_counts: Mapping[str, NoteCounts]
    problems: tuple[str, ...]


@dataclass(frozen=True)
class Chart:
    """What a chart file holds."""

    note_counts: Mapping[str, NoteCounts]
    length_s: float


class SongFolder:
    """A folder YARG loads as a song."""

    _AUDIO_SUFFIXES = frozenset({".ogg", ".opus", ".mp3", ".wav"})
    _FIVE_LANE_PARTS = frozenset(
        {"PART GUITAR", "PART BASS", "PART RHYTHM", "PART GUITAR COOP", "PART KEYS", "PART DRUMS"}
    )
    _REQUIRED_DETAILS = ("name", "artist", "charter")
    _SIMULTANEOUS_TRACKS = 1
    _LENGTH_TOLERANCE_S = 1

    def __init__(self, folder: Path) -> None:
        """Take a folder that exists."""
        if not folder.is_dir():
            raise PipelineError(f"{folder} is not a folder")
        self._folder = folder
        self._chart_file = folder / "notes.mid"
        self._details_file = folder / "song.ini"

    def check(self) -> SongReport:
        """Return what the folder holds and anything that would keep it from playing properly."""
        chart = self._read_chart() if self._chart_file.is_file() else None
        problems = (*self._audio_problems(), *self._chart_problems(chart), *self._detail_problems(chart))
        return SongReport(chart.note_counts if chart else {}, problems)

    def _read_chart(self) -> Chart:
        """Count the chart's notes, leaving out parts with none, as templates carry empty tracks."""
        midi = mido.MidiFile(self._chart_file)
        if midi.type != self._SIMULTANEOUS_TRACKS:
            raise PipelineError(
                f"{self._chart_file} is MIDI type {midi.type}; YARG needs type {self._SIMULTANEOUS_TRACKS}"
            )
        counts = {track.name: self._count_notes(track) for track in midi.tracks if track.name in self._FIVE_LANE_PARTS}
        return Chart({part: count for part, count in counts.items() if any(count.values())}, midi.length)

    @staticmethod
    def _count_notes(track: mido.MidiTrack) -> dict[str, int]:
        """Return a part's number of notes in each difficulty."""
        pitches = [message.note for message in track if message.type == "note_on" and message.velocity > 0]
        return {
            difficulty: sum(base <= pitch < base + LANES_PER_DIFFICULTY for pitch in pitches)
            for difficulty, base in DIFFICULTY_BASE_PITCH.items()
        }

    def _audio_problems(self) -> Iterator[str]:
        """Yield a problem if there is nothing to hear."""
        if not any(file.suffix.lower() in self._AUDIO_SUFFIXES for file in self._folder.iterdir()):
            yield "no audio files"

    def _chart_problems(self, chart: Chart | None) -> Iterator[str]:
        """Yield a missing chart, or each part's missing difficulties."""
        if chart is None:
            yield f"{self._chart_file.name} is missing"
            return
        if not chart.note_counts:
            yield "no charted five-lane or drum parts"
        for part, counts in chart.note_counts.items():
            for difficulty, count in counts.items():
                if count == 0:
                    yield f"{part} has no {difficulty} notes"

    def _detail_problems(self, chart: Chart | None) -> Iterator[str]:
        """Yield missing song details, and a chart that outlasts its song."""
        if not self._details_file.is_file():
            yield f"{self._details_file.name} is missing"
            return
        parser = configparser.ConfigParser(interpolation=None, strict=False)
        parser.read_string(self._details_file.read_text(encoding="utf-8-sig"))
        section = next((name for name in parser.sections() if name.lower() == "song"), None)
        if section is None:
            yield "song.ini has no [song] section"
            return
        details = parser[section]
        for key in self._REQUIRED_DETAILS:
            if not details.get(key, "").strip():
                yield f"song.ini has no {key}"
        song_length_ms = details.get("song_length", "").strip()
        if chart and song_length_ms.isdigit():
            song_length_s = int(song_length_ms) / 1000
            if chart.length_s > song_length_s + self._LENGTH_TOLERANCE_S:
                yield f"notes.mid runs {chart.length_s:.1f}s but song_length is {song_length_s:.1f}s"
