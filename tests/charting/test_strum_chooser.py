import pytest

from yarg_pipeline.charting.charted_strum import ChartedStrum
from yarg_pipeline.charting.strum_chooser import KeptStrums, StrumChooser

GR, RY, G = (0, 1), (1, 2), (0,)


def kept_beats(kept, strums, *, gap_s=0.4, change_gap_s=0.4, move_lanes=1):
    """Return the beats kept of strums given as beats and lanes, at 60 beats a minute."""
    charted = [ChartedStrum(beat, lanes, 0.1) for beat, lanes in strums]
    chosen = StrumChooser(kept, gap_s, change_gap_s, move_lanes).chosen(charted, [beat for beat, _ in strums])
    return [strums[index][0] for index in chosen]


def test_steady_keeps_the_beat_of_fast_strumming():
    strums = [(beat / 4, GR) for beat in range(17)]
    assert kept_beats(KeptStrums.STEADY, strums, gap_s=0.9) == [0, 1, 2, 3, 4]


def test_rhythm_keeps_a_new_chord_that_comes_off_the_beat():
    strums = [(0, GR), (1, GR), (1.5, RY), (2, RY), (3, RY)]
    assert 1.5 in kept_beats(KeptStrums.RHYTHM, strums, gap_s=0.9)
    assert 1.5 not in kept_beats(KeptStrums.STEADY, strums, gap_s=0.9)


@pytest.mark.parametrize(("lanes", "count"), [(GR, 3), (G, 3), (RY, 2)])
def test_a_quick_strum_goes_only_if_the_hand_must_move_for_it(lanes, count):
    strums = [(0, GR), (0.2, lanes), (1, lanes)]
    assert len(kept_beats(KeptStrums.STEADY, strums, gap_s=0.1, change_gap_s=0.3)) == count


@pytest.mark.parametrize(("lane", "count"), [(2, 3), (3, 2)])
def test_a_quick_note_goes_only_if_it_is_far_away(lane, count):
    strums = [(0, G), (0.2, (lane,)), (1, (lane,))]
    assert len(kept_beats(KeptStrums.STEADY, strums, gap_s=0.1, change_gap_s=0.3, move_lanes=3)) == count


def test_nothing_to_choose_from_keeps_nothing():
    assert kept_beats(KeptStrums.STEADY, []) == []
