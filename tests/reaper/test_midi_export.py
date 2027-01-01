import base64

import mido

from yarg_pipeline.reaper.midi_export import MidiExport
from yarg_pipeline.reaper.tempo_map import TempoMap, TempoPoint


def text(delta, kind, words):
    """Return a text event as REAPER writes it."""
    return [f"  <X {delta} 0", "    " + base64.b64encode(bytes([255, kind]) + words.encode()).decode(), "  >"]


def test_a_note_held_past_the_end_ends_with_the_song_and_later_ones_are_left_out(tmp_path):
    block = [
        "HASDATA 1 480 QN",
        *text(0, 3, "OLD NAME"),
        *text(0, 1, "[play]"),
        *text(480, 5, "caf\u00e9"),
        "  E 0 90 60 60",
        "  Em 960 90 62 60",
        "  E 960 80 60 00",
        "  E 0 80 62 00",
        "  E 480 90 64 60",
        "  E 480 80 64 00",
        *text(0, 1, "[late]"),
        "  E 0 b0 7b 00",
    ]
    export = MidiExport(TempoMap((TempoPoint(0, 120), TempoPoint(1, 60))))
    export.add("PART BASS", block, end_beat=4)
    export.save(tmp_path / "notes.mid")
    midi = mido.MidiFile(tmp_path / "notes.mid", charset="utf-8")
    tempos, bass = midi.tracks
    assert [(m.time, mido.tempo2bpm(m.tempo)) for m in tempos if m.type == "set_tempo"] == [(0, 120), (960, 60)]
    tick, seen = 0, []
    for message in bass:
        tick += message.time
        seen.append((tick, message.type, getattr(message, "note", getattr(message, "text", None))))
    assert bass.name == "PART BASS"
    assert seen[1:] == [
        (0, "text", "[play]"),
        (480, "lyrics", "caf\u00e9"),
        (480, "note_on", 0x60),
        (1440, "note_on", 0x62),
        (1920, "note_off", 0x60),
        (1920, "note_off", 0x62),
        (1920, "end_of_track", None),
    ]
