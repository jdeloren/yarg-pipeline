import numpy as np
import pytest
import soundfile as sf

from yarg_pipeline.transcription.repick_listener import RepickListener
from yarg_pipeline.transcription.strum import Strum

RATE = 44100
A2 = 45


@pytest.fixture
def picked(tmp_path):
    """Write one string picked at each time, every stroke a burst that dies away."""

    def write(*times_s):
        time_s = np.arange(3 * RATE) / RATE
        audio = np.random.default_rng(0).normal(0, 0.001, len(time_s))
        for start_s in times_s:
            since = np.maximum(time_s - start_s, 0)
            for harmonic in range(1, 40):
                swell = np.clip(since / (0.06 if harmonic < 4 else 0.002), 0, 1)
                audio += 0.02 * swell * np.exp(-since * 25) * np.sin(2 * np.pi * 110 * harmonic * time_s)
        sf.write(tmp_path / "guitar.wav", audio, RATE)
        return RepickListener(tmp_path / "guitar.wav", min_attack_db=19)

    return write


def strum(start_s):
    return Strum(start_s, start_s + 0.1, (A2,), 0.9)


def test_a_repeated_note_the_detector_missed_is_added_at_the_ringing_pitch(picked):
    found = picked(1.0, 1.2, 1.4).completed([strum(1.0), strum(1.4)])
    assert [s.start_s for s in found] == pytest.approx([1.0, 1.2, 1.4], abs=0.05)
    assert {s.pitches for s in found} == {(A2,)}


def test_nothing_is_added_when_no_strum_is_missing_or_ringing(picked):
    assert picked(1.0, 1.4).completed([strum(1.0), strum(1.4)]) == [strum(1.0), strum(1.4)]
    assert picked(1.0, 2.0).completed([strum(1.0)]) == [strum(1.0)]
    assert picked(1.0).completed([]) == []
