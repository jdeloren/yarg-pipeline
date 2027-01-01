import pytest

from yarg_pipeline.charting.grid import Grid


def test_each_beat_snaps_to_triplets_or_sixteenths_as_its_hits_suggest():
    played = [1.01, 1.34, 1.66, 2.0, 2.26, 2.49, 2.76]
    assert Grid((3, 4, 6, 8)).snap(played) == pytest.approx([1, 4 / 3, 5 / 3, 2, 2.25, 2.5, 2.75])


def test_a_hit_just_before_a_beat_belongs_to_it():
    assert Grid((3, 4)).snap([1.98]) == [2]
