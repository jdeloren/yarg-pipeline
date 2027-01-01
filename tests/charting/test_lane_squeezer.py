from yarg_pipeline.charting.charted_strum import ChartedStrum
from yarg_pipeline.charting.lane_squeezer import LaneSqueezer


def squeezed(*shapes, lanes, most_notes):
    """Return the lanes of a song's strums on fewer lanes."""
    strums = [ChartedStrum(beat, shape, 0.1) for beat, shape in enumerate(shapes)]
    return [strum.lanes for strum in LaneSqueezer(lanes, most_notes).squeezed(strums)]


def test_a_shape_that_fits_stays_and_orange_moves_down():
    assert squeezed((0, 2), (1, 3), (2, 4), (4,), lanes=4, most_notes=3) == [(0, 2), (1, 3), (2, 3), (3,)]


def test_chords_become_single_notes_that_still_move_with_the_hand():
    song = [(0, 2), (1, 3), (2, 4), (1, 3), (0, 2)]
    assert squeezed(*song, lanes=3, most_notes=1) == [(0,), (1,), (2,), (1,), (0,)]


def test_a_shape_moves_further_rather_than_stand_still_beside_another():
    assert squeezed(*[(3,), (4,)] * 4, (3,), lanes=4, most_notes=1)[:2] == [(3,), (3,)]
    assert squeezed(*[(2, 3), (3, 4)] * 4, lanes=3, most_notes=1)[:2] == [(1,), (2,)]
