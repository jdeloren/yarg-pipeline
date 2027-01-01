import sys
from pathlib import Path

import pytest
from tests.conftest import PROJECT

from yarg_pipeline.cli import main as cli
from yarg_pipeline.separation.uvr import Uvr

EXAMPLE = Path(__file__).parents[2] / "yarg-pipeline.example.toml"


def run(monkeypatch, *arguments):
    monkeypatch.setattr(sys, "argv", ["yarg-pipeline", *map(str, arguments)])
    with pytest.raises(SystemExit) as exit_info:
        cli.main()
    return exit_info.value.code


def test_a_failed_step_exits_1_with_its_reason(monkeypatch, capsys, tmp_path):
    assert run(monkeypatch, "song", "check", tmp_path / "none") == 1
    assert "is not a folder" in capsys.readouterr().err


def test_a_song_with_problems_exits_1_and_lists_them(monkeypatch, capsys, tmp_path):
    assert run(monkeypatch, "song", "check", tmp_path) == 1
    assert "PROBLEM: no audio files" in capsys.readouterr().out


def test_misuse_exits_2(monkeypatch):
    assert run(monkeypatch, "chart", "drums") == 2


def test_migrate_writes_a_copy_beside_the_original(monkeypatch, project_file):
    assert run(monkeypatch, "project", "migrate", project_file) == 0
    assert project_file.with_name("song (Reaper 7).rpp").is_file()
    assert project_file.read_text(encoding="utf-8") == PROJECT


def test_drums_are_drafted_from_a_kit_folder(monkeypatch, capsys, project_file, make_clicks, tmp_path):
    (tmp_path / "kit").mkdir()
    stem = make_clicks("kit/kick.wav", [1.0, 2.0], 4)
    arguments = [project_file, tmp_path / "b.rpp", "--stem", stem, "--kit", tmp_path / "kit"]
    assert run(monkeypatch, "chart", "drums", *arguments) == 0
    assert "2 hits written" in capsys.readouterr().out


def test_each_split_uses_its_own_model(monkeypatch):
    used = []
    monkeypatch.setattr(Uvr, "separate", lambda uvr, model, audio, out: used.append(model.method) or {"kick": out})
    assert run(monkeypatch, "--config", EXAMPLE, "audio", "stems", "a.flac", "out") == 0
    assert run(monkeypatch, "--config", EXAMPLE, "audio", "kit", "a.flac", "out") == 0
    assert used == ["demucs", "mdx"]


def test_doctor_exits_1_when_something_is_missing(monkeypatch, capsys, tmp_path):
    settings = tmp_path / "s.toml"
    settings.write_text(EXAMPLE.read_text(encoding="utf-8").replace("C:/", "Z:/none/"), encoding="utf-8")
    assert run(monkeypatch, "--config", settings, "doctor") == 1
    assert "MISSING REAPER" in capsys.readouterr().out
