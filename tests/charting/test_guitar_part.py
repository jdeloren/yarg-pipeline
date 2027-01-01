import numpy as np

from yarg_pipeline.charting.fret_mapper import FretMapper
from yarg_pipeline.charting.grid import Grid
from yarg_pipeline.charting.guitar_part import GuitarPart
from yarg_pipeline.charting.passage import Passage
from yarg_pipeline.charting.riff_finder import RiffFinder
from yarg_pipeline.reaper.tempo_map import TempoMap, TempoPoint
from yarg_pipeline.transcription.strum import Strum

ONE_BEAT_A_SECOND = TempoMap((TempoPoint(0, 60),))


def strum(start_s, *pitches, strength=0.5, length_s=0.1):
    return Strum(start_s, start_s + length_s, pitches, strength)


def frets(pitches):
    return FretMapper().frets([strum(i, *np.atleast_1d(p)) for i, p in enumerate(pitches)], range(len(pitches)))


def test_frets_follow_the_pitch_and_a_repeated_pitch_keeps_its_fret():
    lanes = [lane for (lane,) in frets([48, 50, 53, 53, 50, 48])]
    assert lanes[0] < lanes[1] < lanes[2] == lanes[3] > lanes[4] > lanes[5]


def test_a_power_chord_is_two_frets_and_an_octave_is_one():
    shapes = frets([[48, 55], [48, 60], [48, 52, 55]])
    assert [len(shape) for shape in shapes] == [2, 1, 3]
    assert all(0 <= lane < 5 for shape in shapes for lane in shape)


def test_a_returning_riff_gets_its_first_frets_though_the_music_around_it_differs():
    rng = np.random.default_rng(1)
    riff = list(rng.integers(45, 57, 32))
    pitches = [*riff, *rng.integers(60, 80, 40), *riff]
    lanes = frets(pitches)
    assert lanes[:32] == lanes[72:]


def test_a_song_without_repeats_has_no_riffs():
    strums = [strum(beat, 40 + beat % 12) for beat in range(10)]
    assert RiffFinder().first_times(strums, range(10)) == {}
    assert FretMapper().frets([], []) == []


def test_the_weakest_strums_give_way_when_there_are_too_many():
    part = GuitarPart(tuple(strum(i / 8, 48, strength=(i % 2 + 1) / 4) for i in range(8)), most_per_s=4).playable()
    assert [s.start_s for s in part.strums] == [1 / 8, 3 / 8, 5 / 8, 7 / 8]


def test_strums_that_land_together_keep_the_stronger():
    part = GuitarPart((strum(0.98, 48, strength=0.3), strum(1.05, 50, strength=0.9)))
    assert [(s.start_s, s.pitches) for s in part.snapped(ONE_BEAT_A_SECOND, Grid((1,))).strums] == [(1, (50,))]


def test_only_a_long_note_has_a_tail_and_it_ends_before_the_next():
    part = GuitarPart((strum(1, 48, length_s=5), strum(3, 50, length_s=0.3))).delayed(1)
    assert [(n.beat, n.length_beats) for n in part.notes(ONE_BEAT_A_SECOND)] == [(2, 1.875), (4, 0.125)]


def test_a_passage_keeps_its_own_grid_and_pace_when_the_part_moves():
    quick = Passage(2, 4, 9, Grid((6,)))
    strums = tuple(strum(start_s, 48) for start_s in (1, 1.17, 2.5, 2.67, 2.83, 3))
    part = GuitarPart(strums, most_per_s=2, passages=(quick,)).delayed(10)
    beats = [s.start_s for s in part.snapped(ONE_BEAT_A_SECOND, Grid((1,))).strums]
    assert np.allclose(beats, [11, 12.5, 12 + 2 / 3, 12 + 5 / 6, 13])
