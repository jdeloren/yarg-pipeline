import pytest

from yarg_pipeline.charting.grid import Grid
from yarg_pipeline.charting.vocal_part import SungNote, VocalPart
from yarg_pipeline.reaper.tempo_map import TempoMap, TempoPoint

PART = VocalPart((SungNote(1, 1.5, 57, "o-", 0), SungNote(1.5, 2, 90, "ver", 0), SungNote(4, 5, 30, "here", 1)))


@pytest.fixture
def tempo_map():
    return TempoMap((TempoPoint(0, 120),))


def test_a_phrase_covers_each_line_and_pitches_stay_in_range(tempo_map):
    placed = [(note.beat, note.pitch, note.length_beats) for note in PART.notes(tempo_map)]
    assert placed == [(2, 105, 2), (8, 105, 2), (2, 57, 1), (3, 78, 1), (8, 42, 2)]


def test_each_word_is_on_its_note(tempo_map):
    assert PART.lyrics(tempo_map) == [(2, "o-"), (3, "ver"), (8, "here")]


def test_a_voice_is_not_moved_to_the_grid_but_can_be_delayed_and_cut_short(tempo_map):
    assert PART.snapped(tempo_map, Grid((1,))) == PART
    assert PART.delayed(1).sung[0].start_s == 2
    assert [note.end_s for note in PART.until(4.5).sung] == [1.5, 2, 4.5]
    assert (len(PART), PART.end_s) == (3, 5)
