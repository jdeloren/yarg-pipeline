import pytest

from yarg_pipeline.audio.onsets import find_onsets


def test_hits_are_found_when_they_happen(make_clicks):
    times = [0.5, 1.0, 1.61, 2.2]
    found = find_onsets(make_clicks("a.wav", times, 3))
    assert [onset.time_s for onset in found] == pytest.approx(times, abs=0.012)


def test_silence_has_no_hits(make_clicks):
    assert find_onsets(make_clicks("a.wav", [], 2)) == []
