import numpy as np
import pytest
import soundfile as sf

from yarg_pipeline.audio.kicked_crashes import KickedCrashes
from yarg_pipeline.audio.onsets import Onset

RATE = 44100


@pytest.fixture
def completed(tmp_path):
    """Return a function that hears crashes with kicks, in a stem whose loudness is given as times and decibels."""

    def complete(shape, crashes, kicks, *, min_surge_db=2.5):
        times, levels_db = zip(*shape, strict=True)
        at = np.arange(RATE * 8) / RATE
        noise = np.random.default_rng(1).normal(size=len(at)) * 0.3
        sf.write(tmp_path / "crash.wav", (noise * 10 ** (np.interp(at, times, levels_db) / 20)).astype("float32"), RATE)
        heard = KickedCrashes(
            tmp_path / "crash.wav", [Onset(time_s, 1) for time_s in kicks], min_surge_db=min_surge_db
        ).completed([Onset(time_s, 1) for time_s in crashes])
        return [onset.time_s for onset in heard]

    return complete


FIRST = [(0.95, -60), (1.0, -10), (1.18, -10)]


def test_a_ringing_crash_that_comes_back_with_a_kick_is_struck_again(completed):
    shape = [*FIRST, (1.25, -17), (1.35, -10), (3, -40)]
    assert completed(shape, [1.0], [1.0, 1.2]) == [1.0, 1.2]
    assert completed(shape, [1.0], [1.0, 1.2], min_surge_db=12) == [1.0]


def test_a_crash_that_only_fades_is_struck_once(completed):
    assert completed([*FIRST, (3, -40)], [1.0], [1.0, 1.2, 1.6]) == [1.0]


def test_a_second_crash_counts_when_judging_the_next(completed):
    shape = [*FIRST, (1.25, -17), (1.35, -10), (3, -40)]
    assert completed(shape, [1.0], [1.0, 1.2, 1.3]) == [1.0, 1.2]


def test_a_crash_that_seems_early_is_put_on_the_kick_it_swells_with(completed):
    swelling = [(0.85, -60), (0.9, -35), (1.0, -35), (1.1, -10), (3, -40)]
    assert completed(swelling, [0.9], [1.0]) == [1.0]
    steady = [(0.85, -60), (0.9, -10), (3, -40)]
    assert completed(steady, [0.9], [1.0]) == [0.9]
    assert completed(steady, [0.9], [2.0]) == [0.9]


def test_without_kicks_or_crashes_nothing_changes(completed):
    assert completed(FIRST, [1.0], []) == [1.0]
    assert completed(FIRST, [], [1.0]) == []
