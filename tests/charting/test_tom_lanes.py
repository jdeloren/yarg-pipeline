import pytest

from yarg_pipeline.charting.tom_lanes import TomLanes

LOW, MIDDLE, HIGH = 1, 2, 3


@pytest.mark.parametrize(
    ("pitches", "lanes"),
    [
        ([], []),
        ([100, 102, 99], [MIDDLE, MIDDLE, MIDDLE]),
        ([100, 150, 101, 148], [LOW, MIDDLE, LOW, MIDDLE]),
        ([217, 295, 400, 293, 219], [LOW, MIDDLE, HIGH, MIDDLE, LOW]),
    ],
)
def test_each_tom_keeps_to_one_lane(pitches, lanes):
    assert TomLanes([LOW, MIDDLE, HIGH]).for_pitches(pitches) == lanes


def test_more_toms_than_lanes_share_them():
    assert TomLanes([LOW, MIDDLE]).for_pitches([217, 295, 320, 219, 217]) == [LOW, MIDDLE, MIDDLE, LOW, LOW]
