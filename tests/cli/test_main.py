import base64
import json
import sys
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf
from pydantic import TypeAdapter
from tests.conftest import PROJECT

from yarg_pipeline.catalog.found_song import Cover, FoundSong
from yarg_pipeline.catalog.online_catalog import OnlineCatalog
from yarg_pipeline.cli import main as cli
from yarg_pipeline.lyrics.lyric_aligner import LyricAligner, SungSyllable
from yarg_pipeline.lyrics.lyric_site import LyricSite
from yarg_pipeline.reaper.charting_project import ChartingProject
from yarg_pipeline.reaper.project import Project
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


def test_a_chart_is_retimed_from_a_folder_of_stems(monkeypatch, capsys, project_file, make_clicks, tmp_path):
    drums = PROJECT[PROJECT.index("  <TRACK {B}") : PROJECT.index("  <TRACK {E}")].replace("E 960 90", "E 4320 90")
    parts = "".join(drums.replace("PART DRUMS", f"PART {name}") for name in ("DRUMS", "BASS", "GUITAR"))
    text = PROJECT[: PROJECT.index("  <TRACK {B}")] + parts + PROJECT[PROJECT.index("  <TRACK {E}") :]
    project_file.write_text(text, encoding="utf-8")
    (tmp_path / "stems").mkdir()
    for stem in ("drums", "bass", "guitar"):
        make_clicks(f"stems/{stem}.wav", [0.5 * beat for beat in range(1, 60)], 30)
    arguments = [project_file, tmp_path / "b.rpp", tmp_path / "stems", "--bpm", 120, "--grid", "2"]
    assert run(monkeypatch, "project", "retime", *arguments) == 0
    assert "PART GUITAR: 1 moved, 0 to a quiet spot" in capsys.readouterr().out
    assert (tmp_path / "b.rpp").is_file()


def test_nothing_is_charted_after_the_end_in_the_profile(monkeypatch, project_file, make_clicks, tmp_path):
    (tmp_path / "kit").mkdir()
    make_clicks("kit/kick.wav", [1, 2, 3], 4)
    (tmp_path / "song.toml").write_text('[song]\nend = 2.5\nsections = [{ name = "intro", at = 0 }]\n')
    out = tmp_path / "out.rpp"
    arguments = ("--stem", tmp_path / "kit/kick.wav", "--kit", tmp_path / "kit", "--profile", tmp_path / "song.toml")
    assert run(monkeypatch, "chart", "drums", project_file, out, *arguments) == 0
    assert len(Project(out.read_text(encoding="utf-8")).note_beats("PART DRUMS", {96})) == 2
    assert run(monkeypatch, "project", "outline", out, tmp_path / "x.rpp", tmp_path / "song.toml") == 1


def test_a_kit_piece_can_be_left_out(monkeypatch, capsys, project_file, make_clicks, tmp_path):
    (tmp_path / "kit").mkdir()
    make_clicks("kit/kick.wav", [1, 2, 3], 4)
    make_clicks("kit/toms.wav", [1.5, 2.5], 4)
    (tmp_path / "song.toml").write_text('[drums]\nleave_out = ["toms"]\n')
    arguments = ("--stem", tmp_path / "kit/kick.wav", "--kit", tmp_path / "kit", "--profile", tmp_path / "song.toml")
    assert run(monkeypatch, "chart", "drums", project_file, tmp_path / "out.rpp", *arguments) == 0
    assert "3 hits written" in capsys.readouterr().out


def test_a_section_can_be_heard_with_its_own_choices(monkeypatch, capsys, project_file, make_clicks, tmp_path):
    project_file.write_text(PROJECT.replace('"PART DRUMS"', '"PART GUITAR"'), encoding="utf-8")
    stem = make_clicks("guitar.wav", [1.0, 2.0, 3.0], 4)
    found = [{"start_s": s, "end_s": s + 0.1, "pitch": 48, "strength": x} for s, x in ((1, 0.9), (2, 0.2), (3, 0.2))]
    (tmp_path / "notes.json").write_text(json.dumps(found), encoding="utf-8")
    sections = 'sections = [{ name = "a", at = 0 }, { name = "b", at = 2.5, guitar = { sensitivity = 0.1 } }]'
    (tmp_path / "song.toml").write_text(f"[song]\n{sections}\n", encoding="utf-8")
    options = ("--stem", stem, "--notes", tmp_path / "notes.json", "--profile", tmp_path / "song.toml")
    assert run(monkeypatch, "chart", "guitar", project_file, tmp_path / "out.rpp", *options) == 0
    assert "2 strums written" in capsys.readouterr().out
    again = tmp_path / "again.rpp"
    first = Project((tmp_path / "out.rpp").read_text(encoding="utf-8")).notes("PART GUITAR")
    assert run(monkeypatch, "chart", "guitar", tmp_path / "out.rpp", again, *options, "--section", "b") == 0
    assert Project(again.read_text(encoding="utf-8")).notes("PART GUITAR") == first
    assert run(monkeypatch, "chart", "guitar", project_file, again, *options, "--section", "c") == 1


WORDS = """[
    {"text": "o-", "line": 0, "start_s": 1.0, "end_s": 1.2, "sureness": 0.8},
    {"text": "ver", "line": 0, "start_s": 1.5, "end_s": 1.7, "sureness": 0.0}
]"""


def test_vocals_are_drafted_with_their_words(monkeypatch, capsys, project_file, make_clicks, tmp_path):
    project_file.write_text(project_file.read_text("utf-8").replace("PART DRUMS", "PART VOCALS"), "utf-8")
    (tmp_path / "words.json").write_text(WORDS)
    stem = make_clicks("vocals.wav", [1.0, 1.5], 4)
    out = tmp_path / "b.rpp"
    assert (
        run(monkeypatch, "chart", "vocals", project_file, out, "--stem", stem, "--words", tmp_path / "words.json") == 0
    )
    assert "2 notes" in capsys.readouterr().out
    text = out.read_text("utf-8")
    assert [base64.b64encode(b"\xff\x05" + word).decode() in text for word in (b"o-", b"ver")] == [True, True]


def test_lyrics_are_found_then_timed(monkeypatch, capsys, make_clicks, tmp_path):
    stem, words, out = make_clicks("vocals.wav", [1.0], 4), tmp_path / "song.lrc", tmp_path / "words.json"
    monkeypatch.setattr(LyricSite, "find", lambda self, artist, title, length_s: f"[00:01.00] over {length_s:.0f}")
    assert run(monkeypatch, "lyrics", "find", "Someone", "Song", stem, words, "--yes") == 0
    assert words.read_text("utf-8") == "[00:01.00] over 4\n"
    assert "1 timed lines" in capsys.readouterr().out
    assert run(monkeypatch, "lyrics", "find", "Someone", "Song", stem, words) == 1
    sung = TypeAdapter(list[SungSyllable]).validate_json(WORDS)
    monkeypatch.setattr(LyricAligner, "align", lambda self, vocals, out: sung)
    assert run(monkeypatch, "lyrics", "time", stem, words, out) == 0
    assert "check the lines starting o- at 1 s" in capsys.readouterr().out
    monkeypatch.setattr(LyricAligner, "align", lambda self, vocals, out: sung[:1])
    assert run(monkeypatch, "lyrics", "time", stem, words, out) == 0
    assert "no line is in doubt" in capsys.readouterr().out


def test_bass_is_drafted_from_its_stem(monkeypatch, capsys, project_file, make_clicks, tmp_path):
    project_file.write_text(PROJECT.replace('"PART DRUMS"', '"PART BASS"'), encoding="utf-8")
    time_s = np.arange(44100 * 3) / 44100
    sound = np.sin(2 * np.pi * 98 * time_s) * np.exp(-3 * (time_s % 1)) * (time_s >= 1)
    sf.write(tmp_path / "bass.wav", 0.3 * sound, 44100)
    assert run(monkeypatch, "chart", "bass", project_file, tmp_path / "b.rpp", "--stem", tmp_path / "bass.wav") == 0
    assert "2 notes written" in capsys.readouterr().out
    (tmp_path / "late.toml").write_text("[bass]\ntiming_offset = 0.25", "utf-8")
    early = ("--stem", tmp_path / "bass.wav", "--profile", tmp_path / "late.toml")
    assert run(monkeypatch, "chart", "bass", project_file, tmp_path / "d.rpp", *early) == 0
    usual, moved = (
        ChartingProject(tmp_path / name).difficulty_notes("PART BASS", "expert") for name in ("b.rpp", "d.rpp")
    )
    assert [after.beat - before.beat for before, after in zip(usual, moved, strict=True)] == [-0.25, -0.25]
    silence = make_clicks("silence.wav", [], 4)
    assert run(monkeypatch, "chart", "bass", project_file, tmp_path / "c.rpp", "--stem", silence) == 1
    assert "no bass notes" in capsys.readouterr().err


def test_a_folder_of_stems_is_played_in_a_copy(monkeypatch, capsys, project_file, make_clicks, tmp_path):
    (tmp_path / "stems").mkdir()
    make_clicks("drums.wav", [1.0], 4).rename(tmp_path / "stems" / "drums.wav")
    assert run(monkeypatch, "project", "use-stems", project_file, tmp_path / "b.rpp", tmp_path / "stems") == 0
    assert "drums now play" in capsys.readouterr().out
    assert str(tmp_path / "stems" / "drums.wav") in (tmp_path / "b.rpp").read_text("utf-8")


def test_easier_difficulties_are_made_from_expert(monkeypatch, capsys, project_file, tmp_path):
    guitar, out = tmp_path / "guitar.rpp", tmp_path / "easier.rpp"
    guitar.write_text(project_file.read_text("utf-8").replace("PART DRUMS", "PART GUITAR"), "utf-8")
    assert run(monkeypatch, "chart", "easier", guitar, out, "--part", "PART GUITAR", "--kept", "rhythm") == 0
    assert "1 hard, 1 medium, 1 easy" in capsys.readouterr().out
    pitches = {note.pitch for note in ChartingProject(out).notes("PART GUITAR")}
    assert pitches == {96, 84, 72, 60}
    assert run(monkeypatch, "chart", "easier", project_file, tmp_path / "b.rpp", "--part", "BEAT") == 1
    assert "no Expert notes" in capsys.readouterr().err


def test_easier_drums_have_a_command_of_their_own(monkeypatch, capsys, project_file, tmp_path):
    out = tmp_path / "easier.rpp"
    assert run(monkeypatch, "chart", "easier-drums", project_file, out, "--driven-by", "kick") == 0
    assert "1 hard, 1 medium, 1 easy" in capsys.readouterr().out
    assert {note.pitch for note in ChartingProject(out).notes("PART DRUMS")} == {96, 84, 72, 60}
    assert run(monkeypatch, "chart", "easier", project_file, out, "--part", "PART DRUMS") == 1
    assert "easier-drums" in capsys.readouterr().err
    empty = tmp_path / "empty.rpp"
    empty.write_text(out.read_text("utf-8").replace(" 90 60 ", " 90 30 "), "utf-8")
    assert run(monkeypatch, "chart", "easier-drums", empty, tmp_path / "c.rpp") == 1
    assert "no Expert notes" in capsys.readouterr().err


def test_energy_needs_every_difficulty(monkeypatch, capsys, project_file, tmp_path):
    assert run(monkeypatch, "chart", "energy", project_file, tmp_path / "e.rpp", "--flow", "scarce") == 1
    assert "finish every difficulty" in capsys.readouterr().err


def test_song_details_are_looked_up_then_written_to_fill_in(monkeypatch, capsys, tmp_path):
    settings = EXAMPLE.read_text("utf-8").replace('# charter = "you"', 'charter = "me"')
    (tmp_path / "yarg-pipeline.toml").write_text(
        settings.replace("D:/Music", "none").replace("E:/Music", "gone"), "utf-8"
    )
    monkeypatch.chdir(tmp_path)
    found = FoundSong("Song", "Someone", "Album", "MusicBrainz", year=2009, cover=Cover(b"picture", ".jpg"))
    monkeypatch.setattr(OnlineCatalog, "find", lambda self, artist, title: found)
    out = tmp_path / "Song.song.toml"
    assert run(monkeypatch, "song", "details", "Someone", "Song", out, "-y") == 0
    printed = capsys.readouterr().out
    assert "none is not there" in printed
    assert "still to fill in: genre, difficulty" in printed
    assert 'charter = "me"' in out.read_text("utf-8")
    assert (tmp_path / "Song.song.jpg").read_bytes() == b"picture"
    assert run(monkeypatch, "song", "details", "Someone", "Song", out, "-y") == 1
    monkeypatch.setattr(OnlineCatalog, "find", lambda self, artist, title: None)
    assert run(monkeypatch, "song", "details", "Someone", "Other", tmp_path / "b.toml", "-y") == 0
    assert "from what you typed" in capsys.readouterr().out


def test_an_export_needs_finished_details(monkeypatch, capsys, project_file, tmp_path):
    details = tmp_path / "details.toml"
    details.write_text('title = "A"\n', "utf-8")
    arguments = (project_file, tmp_path, "--stems", tmp_path, "--details", details)
    assert run(monkeypatch, "song", "export", *arguments) == 1
    assert "not finished" in capsys.readouterr().err


def test_a_con_file_needs_to_know_where_magma_is(monkeypatch, capsys, project_file, tmp_path):
    settings = EXAMPLE.read_text("utf-8")
    (tmp_path / "yarg-pipeline.toml").write_text(settings[: settings.index("# Makes CON files")], "utf-8")
    monkeypatch.chdir(tmp_path)
    arguments = (project_file, tmp_path, "--stems", tmp_path, "--details", tmp_path / "a.toml")
    assert run(monkeypatch, "song", "con", *arguments) == 1
    assert "add [magma]" in capsys.readouterr().err


def test_a_new_project_needs_a_template(monkeypatch, capsys, make_clicks, tmp_path):
    (tmp_path / "yarg-pipeline.toml").write_text(EXAMPLE.read_text("utf-8"), "utf-8")
    (tmp_path / "stems").mkdir()
    make_clicks("stems/drums.wav", [beat / 2 for beat in range(2, 50)], 30)
    make_clicks("stems/bass.wav", [beat * 2 for beat in range(1, 14)], 30)
    arguments = (
        "--config",
        tmp_path / "yarg-pipeline.toml",
        "project",
        "new",
        tmp_path / "new.rpp",
        tmp_path / "stems",
    )
    assert run(monkeypatch, *arguments) == 1
    assert "add template to [reaper]" in capsys.readouterr().err
    (tmp_path / "template.rpp").write_text(PROJECT.replace("stick.wav", "C:/stick.wav"), "utf-8")
    assert run(monkeypatch, *arguments, "--template", tmp_path / "template.rpp") == 0
    assert "120.000 BPM" in capsys.readouterr().out


def test_a_lead_guitar_is_followed_where_the_profile_says(monkeypatch, project_file, tmp_path):
    project_file.write_text(PROJECT.replace('"PART DRUMS"', '"PART GUITAR"'), encoding="utf-8")
    seconds = np.arange(44100 * 4) / 44100
    sound = np.sin(2 * np.pi * 220 * seconds) * np.exp(-3 * (seconds % 1)) * (seconds >= 1)
    sf.write(tmp_path / "guitar.wav", np.stack([0.3 * sound] * 2, axis=1), 44100)
    assert run(monkeypatch, "audio", "lead", tmp_path / "guitar.wav", tmp_path / "lead.wav") == 0
    for name, starts, pitch in (("notes", (1, 2, 3), 57), ("lead", (2, 2.25, 2.5), 69)):
        found = [{"start_s": start, "end_s": start + 0.1, "pitch": pitch, "strength": 0.9} for start in starts]
        (tmp_path / f"{name}.json").write_text(json.dumps(found), encoding="utf-8")
    (tmp_path / "song.toml").write_text("[song]\nleads = [{ at = 2, end = 2.9 }]", encoding="utf-8")
    options = (
        "--stem",
        tmp_path / "guitar.wav",
        "--notes",
        tmp_path / "notes.json",
        "--profile",
        tmp_path / "song.toml",
    )
    for out, more, count in (("a.rpp", (), 3), ("b.rpp", ("--lead", tmp_path / "lead.json"), 5)):
        assert run(monkeypatch, "chart", "guitar", project_file, tmp_path / out, *options, *more) == 0
        beats = {note.beat for note in ChartingProject(tmp_path / out).difficulty_notes("PART GUITAR", "expert")}
        assert len(beats) == count
