import numpy as np
import pytest
import soundfile as sf
from mutagen.flac import FLAC, Picture

from yarg_pipeline.catalog.music_library import MusicLibrary


@pytest.fixture
def add(tmp_path):
    """Add a tagged file to a folder of music."""

    def add_file(name, picture=None, **tags):
        file = tmp_path / "music" / name
        file.parent.mkdir(parents=True, exist_ok=True)
        sf.write(file, np.zeros(100), 44100)
        audio = FLAC(file)
        audio.update(tags)
        if picture:
            audio.add_picture(picture)
        audio.save()
        return file

    return add_file


def test_the_first_album_is_found_and_never_a_compilation(add, tmp_path):
    same = {"title": "You and Me (Live)", "artist": "The Band"}
    add("best/23. You & Me (Single).flac", **same, album="Best Of", date="2001", compilation="1")
    library = MusicLibrary([tmp_path / "music", tmp_path / "unplugged"])
    assert library.find("the band", "You & Me") is None
    assert library.missing == [tmp_path / "unplugged"]
    add("again/You & Me.flac", **same, album="Again", date="2015-02-03")
    first = add("first/13 You & Me.flac", **same, album="First", date="2009-06-01", tracknumber="13/13", genre="Rock")
    first.with_name("Folder.jpg").write_bytes(b"picture")
    found = library.find("The Band", "You & Me")
    assert (found.album, found.year, found.track, found.genre) == ("First", 2009, 13, "Rock")
    assert found.cover.data == b"picture"


def test_a_picture_in_the_file_will_do_and_bad_files_are_passed_over(add, tmp_path):
    picture = Picture()
    picture.data, picture.mime = b"inside", "image/png"
    add("a/Song.flac", picture, title="Song", artist="B", album="C")
    add("a/Song untagged.flac")
    (tmp_path / "music" / "a" / "Song.mp3").write_bytes(b"not music")
    found = MusicLibrary([tmp_path / "music"]).find("B", "Song")
    assert (found.cover.data, found.cover.suffix, found.year) == (b"inside", ".png", None)
