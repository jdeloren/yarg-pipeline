import pytest

from yarg_pipeline.errors import PipelineError
from yarg_pipeline.magma.magma_project import MagmaProject
from yarg_pipeline.yarg.song_details import Difficulty, SongDetails

DETAILS = SongDetails(
    title='Say "Hi"',
    artist="A & B",
    album="C",
    year=2009,
    genre="Alternative Rock",
    charter="D",
    rating="family friendly",
    difficulty=Difficulty(guitar=2, drums=4, vocals=3, band=3),
)
PARTS = ("PART GUITAR", "PART DRUMS", "PART VOCALS")


def test_a_project_names_the_song_its_files_and_how_hard_it_is(tmp_path):
    tracks = {"guitar": tmp_path / "guitar.wav", "drum_kit": tmp_path / "drum_kit.wav"}
    file = MagmaProject(DETAILS, PARTS).write(tmp_path, tracks, preview_at_s=1.5, target=tmp_path / "song.rba")
    text = file.read_text("latin-1")
    assert text.count("(") == text.count(")")
    assert "('song_name' \"Say \\qHi\\q\")" in text
    assert "('genre' 'alternative')" in text
    assert "('preview_start_ms' 1500)" in text
    assert "('rank_guitar' 3)" in text
    assert "('rank_bass' 1)" in text
    assert "('bass' ('enabled' 0)" in text
    assert "('guitar' ('enabled' 1)" in text
    assert "guitar.wav" in text
    assert "voice.wav" in text


def test_a_song_without_vocals_has_no_voice(tmp_path):
    file = MagmaProject(DETAILS, PARTS[:2]).write(tmp_path, {}, preview_at_s=0, target=tmp_path / "song.rba")
    text = file.read_text("latin-1")
    assert "('vocal_parts' 0)" in text
    assert "('part0' ('file' \"\") ('enabled' 0))" in text


def test_letters_magma_cannot_write_are_named(tmp_path):
    details = DETAILS.model_copy(update={"title": "\u95c7"})
    with pytest.raises(PipelineError, match="Magma cannot write '\u95c7'"):
        MagmaProject(details, PARTS).write(tmp_path, {}, preview_at_s=0, target=tmp_path / "song.rba")
