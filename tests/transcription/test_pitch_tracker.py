import numpy as np
import pytest
import soundfile as sf

from yarg_pipeline.transcription.pitch_tracker import PitchTracker

RATE = 22050


def sing(pitch, length_s):
    """Return a steady voice: a pitch with overtones."""
    phase = 2 * np.pi * 440 * 2 ** ((pitch - 69) / 12) * np.arange(int(RATE * length_s)) / RATE
    return 0.1 * sum(np.sin(harmonic * phase) / harmonic for harmonic in range(1, 8))


@pytest.fixture
def tracker(tmp_path):
    rest = np.zeros(RATE // 2)
    sf.write(tmp_path / "v.wav", np.concatenate([rest, sing(50, 1), rest, sing(69, 1), rest]), RATE)
    return PitchTracker(tmp_path / "v.wav")


def test_low_and_high_notes_are_heard_at_their_own_octave(tracker):
    assert np.nanmedian(tracker.pitches(0.6, 1.4)) == pytest.approx(50, abs=0.1)
    assert np.nanmedian(tracker.pitches(2.1, 2.9)) == pytest.approx(69, abs=0.1)


def test_silence_has_no_pitch(tracker):
    assert np.isnan(tracker.pitches(1.6, 1.9)).all()


def test_a_loud_overtone_is_not_taken_for_the_pitch(tmp_path):
    phase = 2 * np.pi * 164.8 * np.arange(RATE) / RATE
    plain = 0.1 * np.sin(phase) + 0.05 * np.sin(2 * phase) + 0.1 * np.sin(3 * phase)
    shrill = 0.06 * np.sin(phase) + 0.05 * np.sin(2 * phase) + 0.3 * np.sin(3 * phase)
    sf.write(tmp_path / "v.wav", np.concatenate([plain, shrill]), RATE)
    pitches = PitchTracker(tmp_path / "v.wav").pitches(0.1, 1.9)
    assert np.nanmax(np.abs(pitches - 52)) < 1


def test_two_notes_at_once_are_not_heard_as_a_low_one_that_is_not_there(tmp_path):
    phase = 2 * np.pi * np.arange(RATE) / RATE
    both = sum(0.1 * np.sin(hz * overtone * phase) / overtone for hz in (220, 330) for overtone in (1, 2, 3))
    sf.write(tmp_path / "v.wav", both, RATE)
    assert not (PitchTracker(tmp_path / "v.wav").pitches(0.1, 0.9) < 56).any()
