import subprocess
from pathlib import Path

import pytest

from yarg_pipeline.config import SeparationModel
from yarg_pipeline.errors import PipelineError
from yarg_pipeline.separation import uvr

CLI = Path("uvr.exe")
MODEL = SeparationModel(models_dir=Path("models"), method="demucs", model="v4 | htdemucs_6s")


def test_the_stem_name_is_read_past_brackets_in_the_title():
    assert uvr.stem_name(Path("1_Stay (Wasting Time)_(Drums).wav")) == "drums"
    assert uvr.stem_name(Path("Stay (Wasting Time).wav")) is None


def test_stems_are_renamed_and_never_overwritten(tmp_path, monkeypatch):
    song, out = tmp_path / "エアバスター.flac", tmp_path / "stems"
    song.touch()

    def write_stems(command, check):
        assert command[command.index("--model") + 1] == MODEL.model
        (out / "1_エアバスター_(Drums).wav").touch()
        (out / "1_エアバスター_(Hi-Hat).wav").touch()

    monkeypatch.setattr(uvr.subprocess, "run", write_stems)
    assert uvr.separate(CLI, MODEL, song, out) == {"drums": out / "drums.wav", "hi-hat": out / "hi-hat.wav"}
    with pytest.raises(PipelineError, match="not empty"):
        uvr.separate(CLI, MODEL, song, out)


def test_a_missing_song_or_a_failed_split_is_reported(tmp_path, monkeypatch):
    with pytest.raises(PipelineError, match="not found"):
        uvr.separate(CLI, MODEL, tmp_path / "no.flac", tmp_path / "out")

    def fail(command, check):
        raise subprocess.CalledProcessError(1, "uvr")

    monkeypatch.setattr(uvr.subprocess, "run", fail)
    (tmp_path / "song.flac").touch()
    with pytest.raises(PipelineError, match="could not split"):
        uvr.separate(CLI, MODEL, tmp_path / "song.flac", tmp_path / "out")


def test_a_model_is_installed_only_if_uvr_lists_it(monkeypatch):
    listed = "Demucs (1):\n  v4 | htdemucs_6s  [known]\n"
    monkeypatch.setattr(uvr.subprocess, "run", lambda *_, **__: subprocess.CompletedProcess([], 0, listed))
    assert uvr.is_installed(CLI, MODEL)
    assert not uvr.is_installed(CLI, MODEL.model_copy(update={"model": "other"}))
