import numpy as np
import pytest
import soundfile as sf
from scipy.signal import butter, sosfiltfilt

from yarg_pipeline.charting.stroke import Stroke
from yarg_pipeline.charting.stroke_evener import StrokeEvener

RATE = 44100
TOM_HZ = 295
RATTLE = butter(3, (200, 900), "band", fs=RATE, output="sos")


def write(path, hits, *, seconds=12):
    """Write a stem of strokes, each a time, a loudness and whether it rings like a tom or rattles like a snare."""
    audio, noise = np.zeros(RATE * seconds), np.random.default_rng(1)
    ring = np.arange(RATE // 4) / RATE
    for time_s, loudness, rings in hits:
        sound = np.sin(2 * np.pi * TOM_HZ * ring) if rings else sosfiltfilt(RATTLE, noise.normal(size=len(ring)))
        start = int(time_s * RATE)
        audio[start : start + len(ring)] += loudness * sound * np.exp(-ring * (12 if rings else 40))
    sf.write(path, audio.astype("float32"), RATE)
    return path


@pytest.fixture
def evened(tmp_path):
    """Return a function that evens tom strokes a second apart, given what else the hi-hat's stem holds."""

    def even(strays, *, loudness=(0.3,) * 10):
        hits = [(second + 1.0, loud, True) for second, loud in enumerate(loudness)]
        stems = [write(tmp_path / "toms.wav", hits), write(tmp_path / "hi-hat.wav", strays)]
        return StrokeEvener(stems, max_below_db=7).evened([Stroke(time_s, 1, TOM_HZ) for time_s, _, _ in hits])

    return even


def test_a_tom_in_another_stem_is_charted_if_as_loud_as_the_rest(evened):
    strokes = evened([(3.5, 0.25, True), (5.5, 0.05, True)])
    assert len(strokes) == 11
    assert strokes[3].time_s == pytest.approx(3.5, abs=0.03)
    assert strokes[3].pitch_hz == pytest.approx(TOM_HZ, abs=5)


def test_a_stroke_that_rattles_is_a_snare(evened):
    strokes = evened([(3.5, 1.5, False)])
    assert [stroke.pitch_hz for stroke in strokes if 3.2 < stroke.time_s < 3.8] == [None]


def test_a_stroke_far_softer_than_the_rest_is_left_out(evened):
    strokes = evened([], loudness=(0.3,) * 5 + (0.05,) + (0.3,) * 4)
    assert [round(stroke.time_s) for stroke in strokes] == [1, 2, 3, 4, 5, 7, 8, 9, 10]


def test_soft_strokes_beside_a_loud_passage_are_kept(evened):
    assert len(evened([], loudness=(0.9,) * 4 + (0.1,) * 7)) == 11


def test_too_few_strokes_to_compare_are_left_as_they_are(evened):
    assert len(evened([(1.5, 0.3, True)], loudness=(0.3, 0.01))) == 2
