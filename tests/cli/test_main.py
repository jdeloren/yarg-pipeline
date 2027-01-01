import json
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


def test_a_split_makes_the_stems_named_or_the_usual_ones(monkeypatch, capsys, tmp_path):
    def separate(uvr, model, audio, out):
        out.mkdir()
        for stem in model.makes:
            (out / f"{stem}.wav").touch()
        return {stem: out / f"{stem}.wav" for stem in model.makes}

    monkeypatch.setattr(Uvr, "separate", separate)
    song = tmp_path / "a.flac"
    song.touch()
    for name, options in {"some": ["--stems", "Bass, kick"], "all": [], "kit": ["--from", "drums"]}.items():
        assert run(monkeypatch, "--config", EXAMPLE, "audio", "split", song, tmp_path / name, *options) == 0
    made = {name: {path.stem for path in (tmp_path / name).iterdir()} for name in ("some", "all", "kit")}
    assert made == {
        "some": {"bass", "kick"},
        "all": {"vocals", "drums", "bass", "guitar", "piano", "other"},
        "kit": {"kick", "snare", "toms", "hi-hat", "ride", "crash"},
    }


def test_an_installed_model_is_shown_as_settings(monkeypatch, capsys, tmp_path):
    (tmp_path / "a.ckpt").touch()
    (tmp_path / "a.yaml").touch()
    assert run(monkeypatch, "audio", "install-model", tmp_path / "a.ckpt", tmp_path / "a.yaml", tmp_path / "m") == 0
    assert 'model = "a.ckpt"' in capsys.readouterr().out


def test_doctor_exits_1_when_something_is_missing(monkeypatch, capsys, tmp_path):
    settings = tmp_path / "s.toml"
    settings.write_text(EXAMPLE.read_text(encoding="utf-8").replace("C:/", "Z:/none/"), encoding="utf-8")
    assert run(monkeypatch, "--config", settings, "doctor") == 1
    assert "MISSING REAPER" in capsys.readouterr().out


def test_guitar_is_drafted_from_its_stem_and_notes(monkeypatch, capsys, project_file, make_clicks, tmp_path):
    text = PROJECT.replace('"PART DRUMS"', '"PART GUITAR"')
    project_file.write_text(text, encoding="utf-8")
    stem = make_clicks("guitar.wav", [1.0, 2.0], 4)
    found = [{"start_s": s, "end_s": s + 0.1, "pitch": 48, "strength": x} for s, x in ((1, 0.9), (2, 0.9), (3, 0.1))]
    (tmp_path / "notes.json").write_text(json.dumps(found), encoding="utf-8")
    arguments = [project_file, tmp_path / "b.rpp", "--stem", stem, "--notes", tmp_path / "notes.json", "--rival", stem]
    assert run(monkeypatch, "chart", "guitar", *arguments) == 0
    assert "2 strums written" in capsys.readouterr().out
    (tmp_path / "notes.json").write_text("[]", encoding="utf-8")
    arguments[1] = tmp_path / "c.rpp"
    assert run(monkeypatch, "chart", "guitar", *arguments) == 1
    assert "no guitar strums" in capsys.readouterr().err


def test_a_stem_is_added_to_a_copy(monkeypatch, project_file, make_clicks, tmp_path):
    stem = make_clicks("guitar.wav", [1.0], 2)
    assert run(monkeypatch, "project", "add-stem", project_file, tmp_path / "b.rpp", stem, "GUITAR STEM") == 0
    assert "GUITAR STEM" in (tmp_path / "b.rpp").read_text(encoding="utf-8")
