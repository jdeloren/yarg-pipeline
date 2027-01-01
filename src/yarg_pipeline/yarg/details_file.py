"""Writes the details of a song as the game reads them."""

from collections.abc import Collection, Mapping
from typing import ClassVar

from yarg_pipeline.errors import PipelineError
from yarg_pipeline.yarg.song_details import Rating, SongDetails


class DetailsFile:
    """The text of a song's `song.ini`."""

    NAME = "song.ini"
    _ENERGY_PITCH = 116
    # Notes this many ticks apart or closer are played without a strum.
    _HOPO_TICKS = 170
    _NOT_PLAYED = -1
    _RATINGS: ClassVar[Mapping[Rating, int]] = {"family friendly": 1, "supervision recommended": 2, "mature": 3}
    _DIFFICULTY_KEYS: ClassVar[Mapping[str, tuple[str, str]]] = {
        "PART GUITAR": ("guitar", "diff_guitar"),
        "PART BASS": ("bass", "diff_bass"),
        "PART DRUMS": ("drums", "diff_drums"),
        "PART KEYS": ("keys", "diff_keys"),
        "PART VOCALS": ("vocals", "diff_vocals"),
    }

    def __init__(self, details: SongDetails, parts: Collection[str]) -> None:
        """Take a song's details and the parts it has, refusing a part without a difficulty."""
        self._details = details
        self._difficulty = {key: getattr(details.difficulty, name) for name, key in self._DIFFICULTY_KEYS.values()}
        for part, (name, key) in self._DIFFICULTY_KEYS.items():
            if part not in parts:
                self._difficulty[key] = self._NOT_PLAYED
            elif self._difficulty[key] is None:
                raise PipelineError(f"{part} needs a difficulty: add {name} to [difficulty] in the song file")
        self._has_drums = "PART DRUMS" in parts

    def text(self, *, length_s: float, preview_at_s: float) -> str:
        """Return the file, for audio of a length. Times are seconds into that audio."""
        details = self._details
        lines = {
            "name": details.title,
            "artist": details.artist,
            "album": details.album,
            "track": details.track,
            "year": details.year,
            "genre": details.genre,
            "charter": details.charter,
            "rating": self._RATINGS[details.rating] if details.rating else None,
            "song_length": round(length_s * 1000),
            "preview_start_time": round(preview_at_s * 1000),
            "delay": 0,
            "pro_drums": self._has_drums or None,
            "multiplier_note": self._ENERGY_PITCH,
            "hopo_frequency": self._HOPO_TICKS,
            "diff_band": details.difficulty.band,
            **self._difficulty,
            "diff_drums_real": self._difficulty["diff_drums"],
        }
        return "[song]\n" + "".join(f"{key} = {value}\n" for key, value in lines.items() if value is not None)
