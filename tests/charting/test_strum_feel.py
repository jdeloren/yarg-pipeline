from yarg_pipeline.charting.strum_feel import LightStrums, StrumFeel
from yarg_pipeline.transcription.chord import Chord
from yarg_pipeline.transcription.strum import Strum

C, A_MINOR = Chord(0, (0, 4, 7)), Chord(9, (0, 3, 7))
TWO_NOTES = StrumFeel(LightStrums.TWO_NOTES)
FULL, TOP = (0, 1, 2), (1, 2)


def bars(count, *forces_db, chord=C):
    """Return strums on each beat, hit with the same forces every bar."""
    return [Strum(beat, beat + 0.2, (48, 52, 55), 0.5, chord, force) for beat, force in enumerate(forces_db * count)]


def charted(strums, feel=TWO_NOTES, lanes=FULL):
    return feel.charted(strums, [strum.start_s for strum in strums], [lanes] * len(strums))


def test_light_places_in_the_bar_lose_their_lowest_note_only_if_chosen():
    strums = bars(3, 2, -3, 0, -3)
    assert charted(strums) == [FULL, TOP, FULL, TOP] * 3
    assert charted(strums, StrumFeel()) == [FULL] * 12


def test_one_soft_strum_does_not_break_the_pattern():
    strums = bars(3, 2, 0, 0, 0)
    strums[5] = bars(1, -9, -9)[1]
    assert charted(strums) == [FULL] * 12


def test_a_new_chord_starts_full_and_two_notes_stay_two():
    strums = [*bars(1, 0, -3), *bars(1, -3, -3, chord=A_MINOR)]
    strums = [Strum(beat, beat + 0.2, s.pitches, 0.5, s.chord, s.force_db) for beat, s in enumerate(strums)]
    assert charted(strums) == [FULL, TOP, FULL, TOP]
    assert charted(strums, lanes=(0, 2)) == [(0, 2)] * 4
