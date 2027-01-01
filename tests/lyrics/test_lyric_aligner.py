import json
import subprocess
from itertools import pairwise
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf

from yarg_pipeline.errors import PipelineError
from yarg_pipeline.lyrics import lyric_aligner
from yarg_pipeline.lyrics.lyric_aligner import LyricAligner
from yarg_pipeline.lyrics.lyric_sheet import LyricSheet

SHEET = LyricSheet.parse("[00:01.00] over here\n[00:04.00] now")


def test_the_runner_is_given_the_syllables_and_its_answer_is_read(tmp_path, monkeypatch):
    vocals, out = tmp_path / "v.wav", tmp_path / "v.json"
    vocals.touch()
    given = []

    def run(command, check):
        given.extend(json.loads(Path(command[-2]).read_text()))
        out.write_text('[{"text": "o-", "line": 0, "start_s": 1, "end_s": 1.2, "sureness": 0.9}]')

    monkeypatch.setattr(lyric_aligner.subprocess, "run", run)
    assert [syllable.text for syllable in LyricAligner(SHEET).align(vocals, out)] == ["o-"]
    assert given[0] == {"start_s": 1.0, "words": [["o-", "ver"], ["here"]]}
    assert given[1] == {"start_s": 4.0, "words": [["now"]]}


def test_a_missing_stem_an_existing_file_or_a_failed_run_is_reported(tmp_path, monkeypatch):
    vocals, out = tmp_path / "v.wav", tmp_path / "v.json"
    with pytest.raises(PipelineError, match="not found"):
        LyricAligner(SHEET).align(vocals, out)
    vocals.touch()

    def fail(command, check):
        raise subprocess.CalledProcessError(1, "uv")

    monkeypatch.setattr(lyric_aligner.subprocess, "run", fail)
    with pytest.raises(PipelineError, match="could not be timed"):
        LyricAligner(SHEET).align(vocals, out)
    out.write_text("not json")
    with pytest.raises(PipelineError, match="already exists"):
        LyricAligner(SHEET).align(vocals, out)
    with pytest.raises(PipelineError, match="not a list of timed syllables"):
        LyricAligner.read(out)


@pytest.mark.runner
def test_every_syllable_is_timed_in_order_near_its_line(tmp_path):
    rate = 16000
    sound = np.random.default_rng(0).normal(0, 0.05, rate * 8)
    sf.write(tmp_path / "v.wav", sound, rate)
    sung = LyricAligner(SHEET).align(tmp_path / "v.wav", tmp_path / "v.json")
    assert [syllable.line for syllable in sung] == sorted(syllable.line for syllable in sung)
    assert "".join(syllable.text for syllable in sung).replace("-", "") == "overherenow"
    assert all(before.start_s < after.start_s for before, after in pairwise(sung))
