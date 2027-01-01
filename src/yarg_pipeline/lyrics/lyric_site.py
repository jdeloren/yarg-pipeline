"""Finds a song's lyrics on LRCLIB, a free database that many music players use."""

import json
from http.client import HTTPException
from typing import Any, ClassVar
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from yarg_pipeline.errors import PipelineError


class LyricSite:
    """Looks songs up by artist, title and length, sending nothing else."""

    _SEARCH = "https://lrclib.net/api/search"
    _HEADERS: ClassVar[dict[str, str]] = {"User-Agent": "lyrics-client/1.0"}
    _TIMEOUT_S = 30
    # Further from the recording's length than this, a lyric's times belong to another version.
    _SAME_VERSION_S = 4

    def find(self, artist: str, title: str, *, length_s: float) -> str:
        """Return the lyrics for the version closest in length, with line times only if they fit it."""
        found = [song for song in self._search(artist, title) if song.get("plainLyrics") or song.get("syncedLyrics")]
        if not found:
            raise PipelineError(f"no lyrics found for {title} by {artist}; type them into a text file instead")
        same = [
            song
            for song in found
            if song.get("syncedLyrics") and self._strays_s(song, length_s) <= self._SAME_VERSION_S
        ]
        if same:
            return str(min(same, key=lambda song: self._strays_s(song, length_s))["syncedLyrics"])
        closest = min(found, key=lambda song: (not song.get("plainLyrics"), self._strays_s(song, length_s)))
        if not closest.get("plainLyrics"):
            raise PipelineError(
                f"the lyrics of {title} are timed for another version; type them into a text file instead"
            )
        return str(closest["plainLyrics"])

    def _search(self, artist: str, title: str) -> list[dict[str, Any]]:
        """Return the songs that match."""
        query = urlencode({"artist_name": artist, "track_name": title})
        try:
            with urlopen(Request(f"{self._SEARCH}?{query}", headers=self._HEADERS), timeout=self._TIMEOUT_S) as reply:
                songs: list[dict[str, Any]] = json.load(reply)
        except (OSError, HTTPException, ValueError) as error:
            raise PipelineError(f"the lyrics site did not answer: {error}") from error
        return songs

    @staticmethod
    def _strays_s(song: dict[str, Any], length_s: float) -> float:
        """Return how far a song's length is from the recording's."""
        return abs(float(song.get("duration") or 0) - length_s)
