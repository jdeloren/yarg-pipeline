import numpy as np
import pytest
import soundfile as sf

from yarg_pipeline.transcription.stroke_filter import StrokeFilter
from yarg_pipeline.transcription.strum import Strum

RATE = 44100
G3, B3, D4 = 55, 59, 62


@pytest.fixture
def stem(tmp_path):
    """Write a note struck at 1 and 3 seconds that rings until the next."""
    time_s = np.arange(RATE * 5) / RATE
    since_s = np.where(time_s < 3, time_s - 1, time_s - 3)
    audio = 0.3 * np.sin(2 * np.pi * 196 * time_s) * np.exp(-0.5 * np.maximum(since_s, 0)) * (time_s >= 1)
    sf.write(tmp_path / "guitar.wav", audio, RATE)
    return tmp_path / "guitar.wav"


def strum(start_s, *pitches):
    return Strum(start_s, start_s + 0.5, pitches, 0.7)


def test_a_strum_that_was_not_struck_lets_the_one_before_it_ring_on(stem):
    heard = [strum(1, G3, B3), strum(2, G3), strum(3, G3)]
    passed = StrokeFilter(stem, min_stroke_db=1).passed(heard)
    assert [(each.start_s, each.end_s) for each in passed] == [(1, 2.5), (3, 3.5)]


def test_other_notes_heard_in_the_ringing_do_not_lengthen_it(stem):
    passed = StrokeFilter(stem, min_stroke_db=1).passed([strum(1, G3), strum(2, D4)])
    assert [(each.start_s, each.end_s) for each in passed] == [(1, 1.5)]


def test_at_zero_every_strum_passes(stem):
    heard = [strum(1, G3), strum(2, G3)]
    assert StrokeFilter(stem, min_stroke_db=0).passed(heard) == heard
