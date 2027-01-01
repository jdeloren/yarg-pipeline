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


def test_silence_has_no_pitch_and_ends_a_note(tracker):
    assert np.isnan(tracker.pitches(1.6, 1.9)).all()
    assert tracker.sung_until(0.6, 3) == pytest.approx(1.5, abs=0.06)
    assert tracker.sung_until(1.6, 1.9) == 1.6
