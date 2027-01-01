import subprocess

import pytest

from yarg_pipeline.errors import PipelineError
from yarg_pipeline.magma.magma_compiler import MagmaCompiler

EXE = "MagmaCompilerC3.exe"


def test_magma_runs_in_its_own_folder_and_its_remarks_are_returned(monkeypatch, tmp_path):
    def run(command, *, cwd, **_):
        assert cwd == tmp_path / "magma"
        (tmp_path / "song.rba").write_bytes(b"song")
        assert command[1:] == [str(tmp_path / "song.rbproj"), str(tmp_path / "song.rba")]
        return subprocess.CompletedProcess(command, 0, "Done.\nWARNING: MIDI Compiler: odd\n")

    monkeypatch.setattr(subprocess, "run", run)
    compiler = MagmaCompiler(tmp_path / "magma" / EXE)
    assert compiler.compile(tmp_path / "song.rbproj", tmp_path / "song.rba") == ["WARNING: MIDI Compiler: odd"]


def test_what_magma_refuses_is_said(monkeypatch, tmp_path):
    printed = "Reading\nERROR: MIDI Compiler: bad phrase\n"
    monkeypatch.setattr(subprocess, "run", lambda *_, **__: subprocess.CompletedProcess([], 1, printed))
    with pytest.raises(PipelineError, match="refused the song:\nMIDI Compiler: bad phrase"):
        MagmaCompiler(tmp_path / EXE).compile(tmp_path / "song.rbproj", tmp_path / "song.rba")


def test_a_missing_magma_is_said(tmp_path):
    with pytest.raises(PipelineError, match="could not be started"):
        MagmaCompiler(tmp_path / EXE).compile(tmp_path / "song.rbproj", tmp_path / "song.rba")
