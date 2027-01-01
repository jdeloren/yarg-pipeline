import subprocess
from pathlib import Path

import pytest

from yarg_pipeline.config import SeparationModel
from yarg_pipeline.errors import PipelineError
from yarg_pipeline.separation.uvr import Uvr

CLI = Path("uvr.exe")
MODEL = SeparationModel(models_dir=Path("models"), method="demucs", model="v4 | htdemucs_6s", makes=("drums",))


def test_stems_are_renamed_and_never_overwritten(tmp_path, monkeypatch):
    song, out = tmp_path / "Stay (エア).flac", tmp_path / "stems"
    song.touch()

    def write_stems(command, check):
        assert command[command.index("--model") + 1] == MODEL.model
        assert Path(command[-1]).name == "audio.flac"
        (out / "1_audio_(Drums).wav").touch()
        (out / "1_audio_(Hi-Hat).wav").touch()

    monkeypatch.setattr(subprocess, "run", write_stems)
    assert Uvr(CLI).separate(MODEL, song, out) == {"drums": out / "drums.wav", "hi-hat": out / "hi-hat.wav"}
    with pytest.raises(PipelineError, match="not empty"):
        Uvr(CLI).separate(MODEL, song, out)


def test_a_missing_song_or_a_failed_split_is_reported(tmp_path, monkeypatch):
    with pytest.raises(PipelineError, match="not found"):
        Uvr(CLI).separate(MODEL, tmp_path / "no.flac", tmp_path / "out")

    def fail(command, check):
        raise subprocess.CalledProcessError(1, "uvr")

    monkeypatch.setattr(subprocess, "run", fail)
    (tmp_path / "song.flac").touch()
    with pytest.raises(PipelineError, match="could not split"):
        Uvr(CLI).separate(MODEL, tmp_path / "song.flac", tmp_path / "out")


def test_a_model_is_installed_only_if_uvr_lists_it(monkeypatch):
    listed = "Demucs (1):\n  v4 | htdemucs_6s  [known]\n"
    monkeypatch.setattr(subprocess, "run", lambda *_, **__: subprocess.CompletedProcess([], 0, listed))
    assert Uvr(CLI).has_model(MODEL)
    assert not Uvr(CLI).has_model(MODEL.model_copy(update={"model": "other"}))
