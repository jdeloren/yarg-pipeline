import numpy as np
import pytest
import soundfile as sf

from yarg_pipeline.audio.bar_finder import BarFinder
from yarg_pipeline.audio.tempo_finder import SteadyTempo

RATE = 22050
BEAT_S = 0.5


@pytest.mark.parametrize("pickup", [0, 1, 3])
def test_bars_start_where_the_harmony_changes(tmp_path, pickup):
    seconds = np.arange(int(40 * BEAT_S * RATE)) / RATE
    bar = ((seconds / BEAT_S - pickup) // 4).astype(int)
    pitch = np.array([110, 146.8, 98, 130.8])[bar % 4]
    sf.write(tmp_path / "bass.wav", 0.3 * np.sin(2 * np.pi * pitch * seconds), RATE)
    bar_found = BarFinder([tmp_path / "bass.wav"]).first_bar(SteadyTempo(60 / BEAT_S, 0, 0))
    assert bar_found.at_s == pytest.approx(pickup * BEAT_S)
    assert bar_found.lead > 0.5
