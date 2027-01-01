import subprocess

import pytest

from yarg_pipeline.errors import PipelineError
from yarg_pipeline.magma.onyx import Onyx


def test_a_failed_pack_says_why(monkeypatch, tmp_path):
    monkeypatch.setattr(subprocess, "run", lambda *_, **__: subprocess.CompletedProcess([], 0, "ERROR!", "no folder"))
    with pytest.raises(PipelineError, match="could not make song: ERROR!no folder"):
        Onyx(tmp_path / "onyx.exe").pack(tmp_path, tmp_path / "song")


def test_a_missing_onyx_is_said(tmp_path):
    with pytest.raises(PipelineError, match="could not be started"):
        Onyx(tmp_path / "onyx.exe").unpack(tmp_path / "song.rba", tmp_path / "song")
