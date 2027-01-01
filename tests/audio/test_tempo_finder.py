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
