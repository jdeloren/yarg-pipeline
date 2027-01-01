import numpy as np
import pytest
import soundfile as sf

from yarg_pipeline.transcription.attack_listener import AttackListener
from yarg_pipeline.transcription.chord import Chord
from yarg_pipeline.transcription.strum import Strum

RATE = 22050


@pytest.fixture
def listener(tmp_path):
    """Hear a chord strummed at 0.5, 1 and 1.11 s, each strum louder than what still rings."""
    times = np.arange(2 * RATE) / RATE
    sound = np.zeros(len(times))
    for start_s in (0.5, 1, 1.11):
        since_s = np.maximum(times - start_s, 0)
        fading = (times >= start_s) * np.exp(-30 * since_s)
        sound += fading * sum(np.sin(2 * np.pi * hz * since_s) for hz in (150, 220, 500, 1200, 3000)) / 10
    sf.write(tmp_path / "g.wav", sound, RATE)
    return AttackListener(tmp_path / "g.wav", min_attack_db=8)


def strum(start_s, strength=0.5, chord=None):
    return Strum(start_s, start_s + 0.5, (50, 57), strength, chord)


def test_strums_move_to_the_attack_and_one_without_is_left_out(listener):
    timed = listener.timed([strum(0.53), strum(0.75), strum(0.97, 0.3), strum(1.02, 0.6)])
    assert [s.start_s for s in timed] == pytest.approx([0.5, 1], abs=0.015)
    assert timed[1].strength == 0.6


def test_a_strong_strum_the_detector_missed_is_the_chord_before_it(listener):
    chord = Chord(50, (7,))
    found = listener.completed([strum(0.5, chord=chord), strum(1, chord=chord)], 0.07)
    assert [s.start_s for s in found] == pytest.approx([0.5, 1, 1.11], abs=0.015)
    assert found[-1].chord == chord
    assert found[1].end_s == pytest.approx(1.11, abs=0.015)


def test_a_strum_is_not_added_to_a_riff_or_too_close_to_another(listener):
    assert len(listener.completed([strum(0.5), strum(1)], 0.07)) == 2
    assert listener.completed([], 0.07) == []
