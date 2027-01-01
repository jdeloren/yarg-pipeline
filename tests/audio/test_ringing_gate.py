import numpy as np
import pytest
import soundfile as sf

from yarg_pipeline.audio.onsets import Onset, find_onsets
from yarg_pipeline.audio.ringing_gate import RingingGate

RATE = 44100


@pytest.fixture
def ringing_crash(tmp_path):
    """Write two crashes, at 1 and 3 seconds, that swell for 80 ms and ring unevenly."""
    time_s = np.arange(5 * RATE) / RATE
    level = np.zeros_like(time_s)
    for start_s in (1.0, 3.0):
        since = time_s - start_s
        ring = np.clip(since / 0.08, 0, 1) * np.exp(-since.clip(0) / 1.5) * (1 + 0.05 * np.sin(2 * np.pi * 10 * since))
        level += np.where(since > 0, ring, 0)
    path = tmp_path / "crash.wav"
    sf.write(path, 0.2 * level * np.random.default_rng(0).normal(0, 1, len(level)), RATE)
    return path


def test_ringing_is_not_a_new_hit_and_a_swell_counts_from_its_start(ringing_crash):
    noticed = [Onset(time_s, 1.0) for time_s in (1.08, 1.18, 1.28, 1.5, 1.8, 2.2, 3.08, 3.2, 3.6)]
    kept = RingingGate(ringing_crash, min_rise_db=8, hold_s=0.25).passed(noticed)
    assert [onset.time_s for onset in kept] == pytest.approx([1.0, 3.0], abs=0.03)


def test_a_crash_is_found_from_its_start_though_a_later_ripple_is_stronger(tmp_path):
    time_s = np.arange(3 * RATE) / RATE
    level = np.zeros_like(time_s)
    for start_s, strength in ((1.0, 0.8), (1.07, 0.9), (1.16, 1.0)):
        since = time_s - start_s
        level += np.where(since > 0, strength * np.exp(-since.clip(0) / 0.6), 0)
    path = tmp_path / "crash.wav"
    sf.write(path, 0.1 * level * np.random.default_rng(0).normal(0, 1, len(level)), RATE)
    onsets = find_onsets(path, sensitivity=0.5, keep_ripples=True)
    kept = RingingGate(path, min_rise_db=8, hold_s=0.25).passed(onsets)
    assert [onset.time_s for onset in kept] == pytest.approx([1.0], abs=0.03)


def test_a_crash_noticed_late_is_not_compared_with_itself(ringing_crash):
    kept = RingingGate(ringing_crash, min_rise_db=8, hold_s=0.25).passed([Onset(1.13, 1.0)])
    assert [onset.time_s for onset in kept] == pytest.approx([1.0], abs=0.03)
