import numpy as np
import soundfile as sf

from yarg_pipeline.audio.click_gate import ClickGate
from yarg_pipeline.audio.onsets import Onset

RATE = 44100


def write_kicks(path, struck, *, swells=()):
    """Write kicks, each a time and a loudness, and low swells that stop at their time."""
    audio, ring = np.zeros(RATE * 10), np.arange(RATE // 2) / RATE
    body, click = np.sin(2 * np.pi * 55 * ring), np.sin(2 * np.pi * 3000 * ring) * np.exp(-ring * 400)
    for time_s, loudness in struck:
        start = int(time_s * RATE)
        audio[start : start + len(ring)] += loudness * (body * np.exp(-ring * 12) + 0.2 * click)
    for time_s, loudness in swells:
        end = int(time_s * RATE)
        audio[end - len(ring) : end] += loudness * body * np.exp(-ring[::-1] * 6)
    sf.write(path, audio.astype("float32"), RATE)
    return path


def test_a_swell_is_not_a_kick_but_a_soft_kick_is(tmp_path):
    struck = [(second + 1.0, 0.8) for second in range(6)] + [(7.5, 0.1)]
    stem = write_kicks(tmp_path / "kick.wav", struck, swells=[(9.0, 0.8)])
    times = [*(time_s for time_s, _ in struck), 9.0]
    passed = ClickGate(stem, max_below_usual_db=14).passed([Onset(time_s, 1) for time_s in times])
    assert [onset.time_s for onset in passed] == times[:-1]


def test_no_kicks_pass_as_none(tmp_path):
    assert ClickGate(write_kicks(tmp_path / "kick.wav", []), max_below_usual_db=14).passed([]) == []
