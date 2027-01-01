import numpy as np
import pytest
import soundfile as sf

from yarg_pipeline.transcription.notes import PlayedNote
from yarg_pipeline.transcription.strum import Strum
from yarg_pipeline.transcription.strum_listener import StrumListener

RATE = 44100
F2, C3, F3, G3, C4 = 41, 48, 53, 55, 60


@pytest.fixture
def play(tmp_path):
    """Write distorted strums a second apart, over a little noise."""

    def write(*strums):
        time_s = np.arange(RATE) / RATE
        audio = np.random.default_rng(0).normal(0, 0.002, RATE * len(strums))
        for index, pitches in enumerate(strums):
            strings = sum(
                np.sin(2 * np.pi * 440 * 2 ** ((pitch - 69) / 12) * harmonic * time_s) / harmonic
                for pitch in pitches
                for harmonic in range(1, 8)
            )
            audio[index * RATE : (index + 1) * RATE] += 0.3 * np.tanh(3 * strings) * np.exp(-3 * time_s)
        sf.write(tmp_path / "guitar.wav", audio, RATE)
        return tmp_path / "guitar.wav"

    return write


def note(start_s, pitch, strength=0.5):
    return PlayedNote(start_s=start_s, end_s=start_s + 0.3, pitch=pitch, strength=strength)


def test_a_missed_fifth_is_heard_and_a_lone_note_stays_alone(play):
    stem = play([C3, G3], [C3], [C3, C4], [F3])
    strums = StrumListener(stem).listen([note(0, C3), note(1, C3), note(2, C3), note(2, C4), note(3, F3)])
    assert [strum.pitches for strum in strums] == [(C3, G3), (C3,), (C3, C4), (F3,)]
    assert [strum.is_power_chord for strum in strums] == [True, False, False, False]


def test_notes_that_start_together_are_one_strum(play):
    strums = StrumListener(play([C3], [C3])).listen([note(0.02, C4, 0.9), note(0, C3), note(1, C3)])
    assert strums == [Strum(0, 0.02 + 0.3, (C3, C4), 0.9), Strum(1, 1.3, (C3,), 0.5)]


def test_a_note_at_the_very_end_is_kept(play):
    assert [strum.pitches for strum in StrumListener(play([C3])).listen([note(0.99, C3)])] == [(C3,)]


def test_an_overtone_of_a_lone_string_is_not_a_chord(play):
    strums = StrumListener(play([F2])).listen([note(0, F2), note(0, F3), note(0, C4)])
    assert [strum.pitches for strum in strums] == [(F2, F3)]
