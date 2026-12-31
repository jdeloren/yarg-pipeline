"""Checks a finished song folder: its chart, its details and its audio."""

import configparser
from collections.abc import Iterator, Mapping
from dataclasses import dataclass
from pathlib import Path

import mido

from yarg_pipeline.errors import PipelineError
from yarg_pipeline.midi import DIFFICULTY_BASE_PITCH, LANES_PER_DIFFICULTY

_AUDIO_SUFFIXES = {".ogg", ".opus", ".mp3", ".wav"}
_FIVE_LANE_PARTS = {"PART GUITAR", "PART BASS", "PART RHYTHM", "PART GUITAR COOP", "PART KEYS", "PART DRUMS"}
_REQUIRED_DETAILS = ("name", "artist", "charter")
_SIMULTANEOUS_TRACKS = 1
_LENGTH_TOLERANCE_S = 1

NoteCounts = Mapping[str, int]


@dataclass(frozen=True)
class SongReport:
    """How many notes each part has by difficulty, and what is wrong with the folder."""

    note_counts: Mapping[str, NoteCounts]
    problems: tuple[str, ...]


@dataclass(frozen=True)
class _Chart:
    """What a chart file holds."""

    note_counts: Mapping[str, NoteCounts]
    length_s: float


def check_song_folder(folder: Path) -> SongReport:
    """Return what a song folder holds and anything that would keep it from playing properly."""
    if not folder.is_dir():
        raise PipelineError(f"{folder} is not a folder")
    midi_file, details_file = folder / "notes.mid", folder / "song.ini"
    problems = []
    if not any(file.suffix.lower() in _AUDIO_SUFFIXES for file in folder.iterdir()):
        problems.append("no audio files")
    chart = _Chart({}, 0.0)
    if midi_file.is_file():
        chart = _read_chart(midi_file)
        problems += _chart_problems(chart)
    else:
        problems.append("notes.mid is missing")
    if details_file.is_file():
        problems += _detail_problems(details_file, chart.length_s)
    else:
        problems.append("song.ini is missing")
    return SongReport(chart.note_counts, tuple(problems))


def _read_chart(path: Path) -> _Chart:
    """Count a chart's notes, leaving out parts with none, as templates carry empty tracks."""
    midi = mido.MidiFile(path)
    if midi.type != _SIMULTANEOUS_TRACKS:
        raise PipelineError(f"{path} is MIDI type {midi.type}; YARG needs type {_SIMULTANEOUS_TRACKS}")
    counts = {track.name: _count_notes(track) for track in midi.tracks if track.name in _FIVE_LANE_PARTS}
    return _Chart({part: count for part, count in counts.items() if any(count.values())}, midi.length)


def _count_notes(track: mido.MidiTrack) -> dict[str, int]:
    """Return a part's number of notes in each difficulty."""
    pitches = [message.note for message in track if message.type == "note_on" and message.velocity > 0]
    return {
        difficulty: sum(base <= pitch < base + LANES_PER_DIFFICULTY for pitch in pitches)
        for difficulty, base in DIFFICULTY_BASE_PITCH.items()
    }


def _chart_problems(chart: _Chart) -> Iterator[str]:
    """Yield each part's missing difficulties."""
    if not chart.note_counts:
        yield "no charted five-lane or drum parts"
    for part, counts in chart.note_counts.items():
        for difficulty, count in counts.items():
            if count == 0:
                yield f"{part} has no {difficulty} notes"


def _detail_problems(path: Path, chart_length_s: float) -> Iterator[str]:
    """Yield missing song details, and a chart that outlasts its song."""
    parser = configparser.ConfigParser(interpolation=None, strict=False)
    parser.read_string(path.read_text(encoding="utf-8-sig"))
    section = next((name for name in parser.sections() if name.lower() == "song"), None)
    if section is None:
        yield "song.ini has no [song] section"
        return
    details = parser[section]
    for key in _REQUIRED_DETAILS:
        if not details.get(key, "").strip():
            yield f"song.ini has no {key}"
    song_length_ms = details.get("song_length", "").strip()
    if song_length_ms.isdigit() and chart_length_s > int(song_length_ms) / 1000 + _LENGTH_TOLERANCE_S:
        yield f"notes.mid runs {chart_length_s:.1f}s but song_length is {int(song_length_ms) / 1000:.1f}s"
