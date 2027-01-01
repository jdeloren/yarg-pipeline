from itertools import pairwise

import numpy as np
import pytest

from yarg_pipeline.audio.tempo_finder import SteadyTempo
from yarg_pipeline.charting.grid import Grid
from yarg_pipeline.charting.note_fitter import NoteFitter

BEATS = [1, 2, 3, 3.5, 4, 6, 7, 7.5, 8, 9]


@pytest.fixture
def fitter(make_clicks):
    stem = make_clicks("bass.wav", [0.2 + beat / 2 for beat in BEATS], 6)
    return NoteFitter(stem, SteadyTempo(120, 0.2, 0), Grid((2, 4)))


def test_early_and_uneven_notes_land_on_the_attacks_they_were_meant_for(fitter):
    uneven = np.random.default_rng(3).uniform(-0.03, 0.03, len(BEATS))
    fitted = fitter.fit([0.2 + beat / 2 - 0.11 + off for beat, off in zip(BEATS, uneven, strict=True)])
    assert [note.after_s for note in fitted] == pytest.approx([0.2 + beat / 2 for beat in BEATS])
    assert all(note.attack > 1 for note in fitted)


def test_notes_keep_their_order_and_never_share_a_place(fitter):
    places = [note.after_s for note in fitter.fit([1.18, 1.2, 1.22, 1.7])]
    assert all(before < after for before, after in pairwise(places))
    assert fitter.fit([]) == []
