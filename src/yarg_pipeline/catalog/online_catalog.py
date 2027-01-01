"""Finds songs on MusicBrainz, and album covers in the Cover Art Archive. Both are free and run by volunteers."""

import json
from http.client import HTTPException
from typing import Any, ClassVar
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from yarg_pipeline.catalog.found_song import Cover, FoundSong
from yarg_pipeline.errors import PipelineError


class OnlineCatalog:
    """Looks songs up by artist and title, sending nothing else."""

    NAMES = "musicbrainz.org and coverartarchive.org"
    _SEARCH = "https://musicbrainz.org/ws/2/recording"
    _COVER = "https://coverartarchive.org/release-group"
    _HEADERS: ClassVar[dict[str, str]] = {"User-Agent": "song-details-client/1.0"}
    _TIMEOUT_S = 30
    _MOST_RECORDINGS = 100
    _ALBUM = "Album"
    _NO_DATE = "9999"
    _NOT_FOUND = 404

    def find(self, artist: str, title: str) -> FoundSong | None:
        """Return a song from the first studio album it was on, or None if there is no such album."""
        words = " AND ".join(f"recording:{word}" for word in FoundSong.plain(title).split() if word != "and")
        query = urlencode({"query": f'{words} AND artist:"{artist}"', "fmt": "json", "limit": self._MOST_RECORDINGS})
        recordings = json.loads(self._get(f"{self._SEARCH}?{query}")).get("recordings", [])
        albums = [
            (release.get("date") or self._NO_DATE, recording, release)
            for recording in recordings
            if FoundSong.plain(recording["title"]) == FoundSong.plain(title)
            for release in recording.get("releases", [])
            if self._is_studio_album(release)
        ]
        if not albums:
            return None
        date, recording, release = min(albums, key=lambda album: album[0])
        return FoundSong(
            title=recording["title"],
            artist=recording["artist-credit"][0]["name"],
            album=release["title"],
            source="MusicBrainz",
            year=None if date == self._NO_DATE else int(date[:4]),
            track=self._track(release),
            cover=self._cover(release["release-group"]["id"]),
        )

    def _is_studio_album(self, release: dict[str, Any]) -> bool:
        """Return whether a release is an album of its own, not a live one or a compilation."""
        group = release.get("release-group", {})
        return group.get("primary-type") == self._ALBUM and not group.get("secondary-types")

    @staticmethod
    def _track(release: dict[str, Any]) -> int | None:
        """Return the song's place on a release, if it is a plain number."""
        numbers = [track.get("number", "") for medium in release.get("media", []) for track in medium.get("track", [])]
        return next((int(number) for number in numbers if number.isdigit()), None)

    def _cover(self, album_id: str) -> Cover | None:
        """Return an album's front, or None if the archive does not have it."""
        try:
            data = self._get(f"{self._COVER}/{album_id}/front-500")
        except FileNotFoundError:
            return None
        return Cover(data, ".png" if data.startswith(b"\x89PNG") else ".jpg")

    def _get(self, url: str) -> bytes:
        """Return what a page holds."""
        try:
            with urlopen(Request(url, headers=self._HEADERS), timeout=self._TIMEOUT_S) as reply:
                content: bytes = reply.read()
        except HTTPError as error:
            if error.code == self._NOT_FOUND:
                raise FileNotFoundError(url) from error
            raise PipelineError(f"{url.split('/')[2]} did not answer: {error}") from error
        except (OSError, HTTPException) as error:
            raise PipelineError(f"{url.split('/')[2]} did not answer: {error}") from error
        return content
