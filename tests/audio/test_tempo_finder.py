import numpy as np
import pytest

from yarg_pipeline.audio.tempo_finder import TempoFinder
from yarg_pipeline.errors import PipelineError


def test_a_rough_tempo_is_refined(make_clicks):
    song = make_clicks("a.wav", 0.2 + np.arange(115) * 60 / 137.3, 52)
    tempo = TempoFinder(song).near(137)
    assert tempo.bpm == pytest.approx(137.3, abs=0.02)
    assert tempo.first_beat_s == pytest.approx(0.2, abs=0.02)
    assert tempo.worst_drift_s < 0.02


def test_a_wrong_tempo_is_refused(make_clicks):
    song = make_clicks("a.wav", 0.2 + np.arange(115) * 60 / 137.3, 52)
    with pytest.raises(PipelineError, match="no steady beat"):
        TempoFinder(song).near(113)


def test_a_steady_tempo_is_found_without_a_hint(make_clicks):
    stem = make_clicks("drums.wav", [0.3 + beat * 60 / 97 for beat in range(90)], 57)
    assert TempoFinder(stem).find().bpm == pytest.approx(97, abs=0.01)


def test_a_song_without_one_tempo_is_refused(make_clicks):
    times = np.cumsum(np.random.default_rng(1).uniform(0.2, 1.1, 90))
    with pytest.raises(PipelineError, match="does not seem to hold one tempo"):
        TempoFinder(make_clicks("drums.wav", times, times[-1] + 1)).find()
