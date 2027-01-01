import pytest

from yarg_pipeline.errors import PipelineError
from yarg_pipeline.yarg.song_details import Difficulty, SongDetails, Volume
from yarg_pipeline.yarg.song_sheet import SongSheet

KNOWN = {"title": 'The "One"', "artist": "B", "album": "C", "year": 2009, "genre": "Rock", "charter": "D"}

TABLES = ("difficulty", "volume")


def test_a_new_file_has_every_detail_and_says_what_is_missing(tmp_path):
    file = tmp_path / "song.toml"
    assert SongSheet(file).write({"title": "A", "artist": "B"}) == ["album", "year", "genre", "charter", "difficulty"]
    text = file.read_text("utf-8")
    assert all(
        f"{name} =" in text
        for name in (*SongDetails.model_fields, *Difficulty.model_fields, *Volume.model_fields)
        if name not in TABLES
    )
    with pytest.raises(PipelineError, match="not finished: album: field required"):
        SongSheet(file).read()
    with pytest.raises(PipelineError, match="already exists"):
        SongSheet(file).write({})


def test_a_finished_file_is_read_and_its_cover_is_beside_it(tmp_path):
    file = tmp_path / "song.toml"
    SongSheet(file).write({**KNOWN, "cover": "front.png"})
    file.write_text(file.read_text("utf-8").replace("# band = 3", "band = 3"), "utf-8")
    details = SongSheet(file).read()
    assert details.title == 'The "One"'
    assert details.cover == tmp_path / "front.png"
    assert details.difficulty.band == 3
    with pytest.raises(PipelineError, match="not a usable song file"):
        SongSheet(tmp_path / "none.toml").read()
