from yarg_pipeline.transcription.lead_line import LeadLine
from yarg_pipeline.transcription.notes import PlayedNote
from yarg_pipeline.transcription.strum import Strum


def note(start_s, pitch, strength=0.7):
    return PlayedNote(start_s=start_s, end_s=start_s + 0.2, pitch=pitch, strength=strength)


def test_a_lead_takes_over_only_in_its_moments():
    strums = [Strum(at, at + 0.2, (48, 55), 0.9) for at in (1, 2, 2.5, 3)]
    line = LeadLine((note(1.1, 76), note(2.1, 76), note(2.4, 78)), ((2, 3),))
    assert [(strum.start_s, strum.pitches) for strum in line.over(strums)] == [
        (1, (48, 55)),
        (2.1, (76,)),
        (2.4, (78,)),
        (3, (48, 55)),
    ]


def test_overtones_other_guitars_and_doubtful_notes_are_left_out():
    heard = (note(1, 76), note(1.02, 88, 0.5), note(1.3, 78), note(1.5, 59), note(1.6, 77, 0.2), note(1.8, 76))
    assert [strum.root for strum in LeadLine(heard, ((0, 9),)).over([])] == [76, 78, 76]
