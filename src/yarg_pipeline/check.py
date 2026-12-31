"""Check a finished YARG song folder: notes.mid, song.ini and audio."""

import configparser
from dataclasses import dataclass, field
from pathlib import Path

import mido

AUDIO = {".ogg", ".opus", ".mp3", ".wav"}
FIVE_LANE = {
    "PART GUITAR", "PART BASS", "PART RHYTHM", "PART GUITAR COOP", "PART KEYS", "PART DRUMS",
}
# First of the five playable notes in each difficulty
DIFFICULTIES = {"easy": 60, "medium": 72, "hard": 84, "expert": 96}


@dataclass
class Report:
    counts: dict[str, dict[str, int]] = field(default_factory=dict)
    problems: list[str] = field(default_factory=list)


def check(folder: Path) -> Report:
    report = Report()
    midi, ini = folder / "notes.mid", folder / "song.ini"
    if not any(f.suffix.lower() in AUDIO for f in folder.iterdir()):
        report.problems.append("no audio files")

    length = 0.0
    if midi.is_file():
        length = _check_midi(midi, report)
    else:
        report.problems.append("notes.mid is missing")

    if ini.is_file():
        _check_ini(ini, length, report)
    else:
        report.problems.append("song.ini is missing")
    return report


def _check_midi(path: Path, report: Report) -> float:
    midi = mido.MidiFile(path)
    if midi.type != 1:
        report.problems.append(f"notes.mid is MIDI type {midi.type}; it must be type 1")
        return 0.0
    for track in midi.tracks:
        if track.name not in FIVE_LANE:
            continue
        hits = [m.note for m in track if m.type == "note_on" and m.velocity > 0]
        counts = {
            d: sum(base <= n < base + 5 for n in hits) for d, base in DIFFICULTIES.items()
        }
        if not any(counts.values()):
            continue  # an empty template track, not an unfinished part
        report.counts[track.name] = counts
        for difficulty, count in counts.items():
            if count == 0:
                report.problems.append(f"{track.name} has no {difficulty} notes")
    if not report.counts:
        report.problems.append("no charted five-lane or drum parts")
    return midi.length


def _check_ini(path: Path, midi_length: float, report: Report) -> None:
    ini = configparser.ConfigParser(interpolation=None, strict=False)
    ini.read_string(path.read_text(encoding="utf-8-sig"))
    section = next((s for s in ini.sections() if s.lower() == "song"), None)
    if section is None:
        report.problems.append("song.ini has no [song] section")
        return
    for key in ("name", "artist", "charter"):
        if not ini[section].get(key, "").strip():
            report.problems.append(f"song.ini has no {key}")
    ms = ini[section].get("song_length", "").strip()
    if ms.isdigit() and midi_length > int(ms) / 1000 + 1:
        report.problems.append(
            f"notes.mid runs {midi_length:.1f}s but song_length is {int(ms) / 1000:.1f}s"
        )
