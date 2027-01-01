import numpy as np
import soundfile as sf

from yarg_pipeline.transcription.quiet_gate import QuietGate
from yarg_pipeline.transcription.strum import Strum

RATE = 8000


def test_only_strums_far_below_the_usual_level_are_left_out(tmp_path):
    levels = [0.5, 0.5, 0.2, 0.5, 0.005]
    audio = np.concatenate([level * np.sin(np.arange(RATE) * 2 * np.pi * 220 / RATE) for level in levels])
    sf.write(tmp_path / "guitar.wav", audio, RATE)
    gate = QuietGate(tmp_path / "guitar.wav", max_below_usual_db=20)
    strums = [Strum(second, second + 0.5, (50,), 0.6) for second in range(6)]
    assert [strum.start_s for strum in gate.passed(strums)] == [0, 1, 2, 3]
    assert gate.passed([]) == []
