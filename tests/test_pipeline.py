from pathlib import Path

import mido
import pytest

from yarg_pipeline import stems
from yarg_pipeline.check import check
from yarg_pipeline.config import Config, Model, load

MODEL = Model(Path("models"), "demucs", "v4 | htdemucs_6s")
CFG = Config(Path("uvr.exe"), MODEL, MODEL, Path("reaper.exe"))


def make_song(folder, notes=(60, 72, 84, 96), ini="name = A\nartist = B\ncharter = C\n"):
    midi = mido.MidiFile(type=1)
    midi.tracks.append(mido.MidiTrack())
    for name, pitches in (("PART DRUMS", notes), ("PART BASS", ())):
        track = mido.MidiTrack([mido.MetaMessage("track_name", name=name)])
        for n in pitches:
            track.append(mido.Message("note_on", note=n, velocity=96, time=480))
            track.append(mido.Message("note_off", note=n, time=120))
        midi.tracks.append(track)
    midi.save(folder / "notes.mid")
    (folder / "song.ini").write_text("[song]\n" + ini, encoding="utf-8")
    (folder / "song.ogg").touch()


def test_complete_song_passes_and_empty_tracks_are_ignored(tmp_path):
    make_song(tmp_path)
    report = check(tmp_path)
    assert report.problems == []
    assert list(report.counts) == ["PART DRUMS"]


def test_missing_difficulty_is_reported(tmp_path):
    make_song(tmp_path, notes=(72, 84, 96))
    assert check(tmp_path).problems == ["PART DRUMS has no easy notes"]


def test_chart_longer_than_song_is_reported(tmp_path):
    make_song(tmp_path, ini="name = A\nartist = B\ncharter = C\nsong_length = 500\n")
    assert "song_length is 0.5s" in check(tmp_path).problems[0]


def test_empty_folder_reports_everything(tmp_path):
    assert len(check(tmp_path).problems) == 3


def test_stem_name_ignores_brackets_in_title():
    assert stems.stem_name(Path("1_Stay (Wasting Time)_(Drums).wav")) == "drums"
    assert stems.stem_name(Path("Stay (Wasting Time).wav")) is None


def test_separate_renames_stems(tmp_path, monkeypatch):
    song = tmp_path / "エアバスター.flac"
    song.touch()
    out = tmp_path / "stems"

    def fake_uvr(cmd, check):
        (out / "1_エアバスター_(Drums).wav").touch()
        (out / "1_エアバスター_(Bass).wav").touch()

    monkeypatch.setattr(stems.subprocess, "run", fake_uvr)
    assert set(stems.separate(CFG, MODEL, song, out)) == {"drums", "bass"}
    assert (out / "drums.wav").is_file()
    with pytest.raises(FileExistsError):
        stems.separate(CFG, MODEL, song, out)


def test_example_config_loads():
    root = Path(__file__).parents[1]
    assert load(root / "yarg-pipeline.example.toml").kit.method == "mdx"
