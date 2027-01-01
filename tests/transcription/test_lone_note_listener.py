import pytest

from yarg_pipeline.transcription.lone_note_listener import LoneNoteListener
from yarg_pipeline.transcription.notes import PlayedNote

G1, G2, D2 = 31, 43, 38


def note(start_s, pitch, strength, length_s=0.3):
    return PlayedNote(start_s=start_s, end_s=start_s + length_s, pitch=pitch, strength=strength)


def test_an_overtone_gives_way_to_its_clear_source():
    heard = [note(0, G2, 0.6), note(0.02, G1, 0.5, 0.8), note(1, G1, 0.2), note(1, D2, 0.7)]
    played = LoneNoteListener(together_s=0.08).listen(heard)
    assert [(each.start_s, each.pitches, each.strength) for each in played] == [(0, (G1,), 0.6), (1, (D2,), 0.7)]
    assert played[0].end_s == pytest.approx(0.82)


def test_a_lower_note_still_ringing_is_not_played():
    (played,) = LoneNoteListener(together_s=0.08).listen([note(0, D2, 0.5), note(0.05, G2, 0.55)])
    assert played.pitches == (G2,)
