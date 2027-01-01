import base64

from yarg_pipeline.reaper.midi_event import MidiEvent


def test_a_text_event_is_written_exactly_as_reaper_saves_one():
    first, payload, end = MidiEvent.for_text(10, "[prc_intro]").lines(previous_tick=0)
    assert first.split() == ["<X", "4800", "0", "0", "0", "1", "[prc_intro]"]
    assert base64.b64decode(payload) == b"\xff\x01[prc_intro]"
    assert end.strip() == ">"
