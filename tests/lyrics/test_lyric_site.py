import io
import json

import pytest

from yarg_pipeline.errors import PipelineError
from yarg_pipeline.lyrics import lyric_site
from yarg_pipeline.lyrics.lyric_site import LyricSite


def answer_with(monkeypatch, songs):
    asked = []

    def reply(request, timeout):
        asked.append(request.full_url)
        return io.BytesIO(json.dumps(songs).encode())

    monkeypatch.setattr(lyric_site, "urlopen", reply)
    return asked


def song(duration, plain="words", synced=None):
    return {"duration": duration, "plainLyrics": plain, "syncedLyrics": synced}


def test_the_timed_version_nearest_in_length_is_used(monkeypatch):
    asked = answer_with(monkeypatch, [song(200, synced="live"), song(181, synced="near"), song(180, synced="exact")])
    assert LyricSite().find("A & B", "Song", length_s=180) == "exact"
    assert asked == ["https://lrclib.net/api/search?artist_name=A+%26+B&track_name=Song"]


def test_times_from_another_version_are_not_used(monkeypatch):
    answer_with(monkeypatch, [song(300, plain="live words", synced="live times"), song(200, plain="plain")])
    assert LyricSite().find("A", "B", length_s=180) == "plain"
    answer_with(monkeypatch, [song(300, plain=None, synced="live times")])
    with pytest.raises(PipelineError, match="another version"):
        LyricSite().find("A", "B", length_s=180)


def test_no_lyrics_or_no_answer_is_reported(monkeypatch):
    answer_with(monkeypatch, [song(180, plain=None)])
    with pytest.raises(PipelineError, match="no lyrics found"):
        LyricSite().find("A", "B", length_s=180)

    def fail(request, timeout):
        raise OSError("offline")

    monkeypatch.setattr(lyric_site, "urlopen", fail)
    with pytest.raises(PipelineError, match="did not answer"):
        LyricSite().find("A", "B", length_s=180)
