import numpy as np
import pytest
import soundfile as sf

from yarg_pipeline.errors import PipelineError
from yarg_pipeline.transcription.bleed_filter import BleedFilter
from yarg_pipeline.transcription.notes import PlayedNote

RATE = 44100
A3, E4 = 57, 64


def tone(path, levels, rate=RATE):
    """Write pitches sounding together at given levels for a second."""
    time_s = np.arange(rate) / rate
    sf.write(path, sum(level * np.sin(2 * np.pi * 440 * 2 ** ((p - 69) / 12) * time_s) for p, level in levels), rate)
    return path


def test_only_notes_louder_in_their_own_stem_pass(tmp_path):
    guitar = tone(tmp_path / "guitar.wav", [(A3, 0.4), (E4, 0.05)])
    strings = tone(tmp_path / "strings.wav", [(A3, 0.05), (E4, 0.4)])
    notes = [PlayedNote(start_s=0.2, end_s=0.5, pitch=pitch, strength=0.5) for pitch in (A3, E4)]
    assert BleedFilter(guitar, strings, min_lead_db=-3).passed(notes) == notes[:1]
    assert BleedFilter(guitar, strings, min_lead_db=-30).passed(notes) == notes


def test_stems_must_share_a_sample_rate(tmp_path):
    with pytest.raises(PipelineError, match="sample rates"):
        BleedFilter(tone(tmp_path / "a.wav", [(A3, 1)]), tone(tmp_path / "b.wav", [(A3, 1)], 48000), min_lead_db=0)
