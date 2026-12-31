import subprocess

import numpy as np
import pytest
import soundfile as sf

from yarg_pipeline.errors import PipelineError
from yarg_pipeline.transcription import notes

RATE = 44100
C3, F3, G3 = 48, 53, 55


def pluck(pitches, length_s):
    """Return the pitches sounding together, with a string's overtones, dying away."""
    time_s = np.arange(int(RATE * length_s)) / RATE
    sound = sum(
        np.sin(2 * np.pi * 440 * 2 ** ((pitch - 69) / 12) * harmonic * time_s) / harmonic
        for pitch in pitches
        for harmonic in range(1, 6)
    )
    return 0.2 * sound * np.exp(-2 * time_s)


@pytest.mark.runner
def test_a_power_chord_and_a_fast_note_are_both_heard(tmp_path):
    rest = np.zeros(RATE // 2)
    sf.write(tmp_path / "riff.wav", np.concatenate([rest, pluck([C3, G3], 1), rest, pluck([F3], 0.1), rest]), RATE)
    found = notes.transcribe(tmp_path / "riff.wav", tmp_path / "riff.json")
    assert {note.pitch for note in found if note.start_s < 1.5} >= {C3, G3}
    assert found[0].start_s == pytest.approx(0.5, abs=0.05)
    assert F3 in {note.pitch for note in found if note.start_s == pytest.approx(2.0, abs=0.05)}


def test_a_missing_stem_an_existing_file_or_a_failed_run_is_reported(tmp_path, monkeypatch):
    stem, out = tmp_path / "a.wav", tmp_path / "a.json"
    with pytest.raises(PipelineError, match="not found"):
        notes.transcribe(stem, out)
    stem.touch()

    def fail(command, check):
        raise subprocess.CalledProcessError(1, "uv")

    monkeypatch.setattr(notes.subprocess, "run", fail)
    with pytest.raises(PipelineError, match="could not read the notes"):
        notes.transcribe(stem, out)
    out.touch()
    with pytest.raises(PipelineError, match="already exists"):
        notes.transcribe(stem, out)
