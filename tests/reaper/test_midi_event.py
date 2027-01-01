import base64

from yarg_pipeline.midi import Note
from yarg_pipeline.reaper.midi_event import MidiEvent


def test_a_text_event_is_written_exactly_as_reaper_saves_one():
    first, payload, end = MidiEvent.for_text(10, "[prc_intro]").lines(previous_tick=0)
    assert first.split() == ["<X", "4800", "0", "0", "0", "1", "[prc_intro]"]
    assert base64.b64decode(payload) == b"\xff\x01[prc_intro]"
    assert end.strip() == ">"


def test_a_lyric_is_written_exactly_as_in_projects_reaper_already_opens():
    first, payload, _ = MidiEvent.for_text(1, "'til", is_lyric=True).lines(previous_tick=0)
    assert first.split() == ["<X", "480", "0"]
    assert base64.b64decode(payload) == b"\xff\x05'til"


def test_a_note_that_ends_where_the_next_begins_does_not_overlap_it():
    third = 1 / 3 + 0.0009
    for index in range(50):
        _, end = MidiEvent.for_note(Note(index * third, 60, third))
        start, _ = MidiEvent.for_note(Note((index + 1) * third, 62, third))
        assert end.tick <= start.tick
