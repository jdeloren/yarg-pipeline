from yarg_pipeline.charting.chord_shapes import ChordShapes
from yarg_pipeline.charting.fret_mapper import FretMapper
from yarg_pipeline.transcription.chord import Chord
from yarg_pipeline.transcription.strum import Strum

D, A, E = Chord(50, (16,)), Chord(49, (15,)), Chord(52, (15,))


def test_one_shape_slides_with_the_root():
    progression = [*[D] * 6, *[A] * 6, *[E] * 6, *[D] * 6] * 3
    assert ChordShapes().frets(progression) == {A: (0, 2), D: (1, 3), E: (2, 4)}


def test_power_chords_are_side_by_side_and_full_chords_are_three_lanes():
    assert ChordShapes.shape(Chord(40, (7, 12))) == (0, 1)
    assert ChordShapes.shape(Chord(48, (4, 7))) == ChordShapes.shape(Chord(45, (7, 15))) == (0, 1, 2)
    assert ChordShapes.shape(Chord(48, (5,))) == ChordShapes.shape(Chord(48, ())) == (0, 2)


def test_chords_keep_their_shape_and_riffs_between_them_still_follow_the_pitch():
    chords = [D, D, A, A, None, None, D, D, E, E]
    pitches = [50, 50, 49, 49, 45, 57, 50, 50, 52, 52]
    strums = [Strum(i, i + 0.5, (p,), 0.9, chord) for i, (p, chord) in enumerate(zip(pitches, chords, strict=True))]
    frets = FretMapper().frets(strums, range(10))
    assert frets[0] == frets[1] == frets[6] == frets[7]
    assert frets[2] == frets[3] != frets[0] != frets[8]
    assert frets[4][0] < frets[5][0]
    assert len(frets[4]) == len(frets[5]) == 1
    assert ChordShapes().frets([]) == {}


def test_two_long_chords_differ_even_with_one_passing_strum_between():
    c_major, passing, a_minor = Chord(48, (4, 7)), Chord(50, (5,)), Chord(45, (7, 15))
    frets = ChordShapes().frets([*[c_major] * 20, passing, *[a_minor] * 20])
    assert frets[c_major] != frets[a_minor]
