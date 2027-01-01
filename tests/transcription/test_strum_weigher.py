import numpy as np
import soundfile as sf

from yarg_pipeline.transcription.strum import Strum
from yarg_pipeline.transcription.strum_weigher import StrumWeigher

RATE = 44100


def test_a_harder_strum_weighs_more_than_those_around_it(tmp_path):
    time_s = np.arange(RATE * 5) / RATE
    noise = np.random.default_rng(0).normal(0, 0.1, len(time_s)) * np.exp(-30 * (time_s % 1))
    sf.write(tmp_path / "guitar.wav", noise * np.where(time_s // 1 == 2, 2, 1), RATE)
    strums = [Strum(start_s, start_s + 0.2, (48,), 0.5) for start_s in range(5)]
    forces_db = [strum.force_db for strum in StrumWeigher(tmp_path / "guitar.wav").weighed(strums)]
    assert np.allclose(forces_db, [0, 0, 6, 0, 0], atol=1)
