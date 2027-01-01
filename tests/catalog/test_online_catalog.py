import io
import json
from urllib.error import HTTPError

import pytest

from yarg_pipeline.catalog import online_catalog
from yarg_pipeline.catalog.online_catalog import OnlineCatalog
from yarg_pipeline.errors import PipelineError


def release(album, date, kind="Album", also=()):
    group = {"id": album.lower(), "primary-type": kind, "secondary-types": list(also)}
    return {"title": album, "date": date, "release-group": group, "media": [{"track": [{"number": "13"}]}]}


def answer_with(monkeypatch, releases, cover=b"\x89PNG", title="You and Me"):
    asked = []
    found = {"recordings": [{"title": title, "artist-credit": [{"name": "The Band"}], "releases": releases}]}

    def reply(request, timeout):
        asked.append(request.full_url)
        if "coverart" in request.full_url:
            if cover is None:
                raise HTTPError(request.full_url, 404, "none", {}, None)
            return io.BytesIO(cover)
        return io.BytesIO(json.dumps(found).encode())

    monkeypatch.setattr(online_catalog, "urlopen", reply)
    return asked


def test_the_first_studio_album_is_used_with_its_cover(monkeypatch):
    releases = [
        release("Live", "2001", also=["Live"]),
        release("Single", "2000", kind="Single"),
        release("Later", "2015-01-01"),
        release("First", "2009-06-02"),
    ]
    asked = answer_with(monkeypatch, releases)
    found = OnlineCatalog().find("The Band", "You & Me")
    assert (found.album, found.year, found.track, found.cover.suffix) == ("First", 2009, 13, ".png")
    assert asked[1] == "https://coverartarchive.org/release-group/first/front-500"


def test_a_song_without_an_album_or_a_cover_is_no_error(monkeypatch):
    answer_with(monkeypatch, [release("Live", "2001", also=["Live"])])
    assert OnlineCatalog().find("The Band", "You & Me") is None
    answer_with(monkeypatch, [release("First", "")], cover=None)
    found = OnlineCatalog().find("The Band", "You & Me")
    assert (found.year, found.cover) == (None, None)


def test_no_answer_is_reported(monkeypatch):
    def fail(request, timeout):
        raise OSError("offline")

    monkeypatch.setattr(online_catalog, "urlopen", fail)
    with pytest.raises(PipelineError, match=r"musicbrainz\.org did not answer"):
        OnlineCatalog().find("A", "B")
