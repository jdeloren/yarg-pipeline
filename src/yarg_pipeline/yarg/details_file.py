"""Writes the details of a song as the game reads them."""

from collections.abc import Collection

from yarg_pipeline.midi import HOPO_TICKS
from yarg_pipeline.yarg.song_details import SongDetails


class DetailsFile:
    """The text of a song's `song.ini`."""

    NAME = "song.ini"
    _ENERGY_PITCH = 116
    _NOT_PLAYED = -1
    _PARTS = ("guitar", "bass", "drums", "keys", "vocals")

    def __init__(self, details: SongDetails, parts: Collection[str]) -> None:
        """Take a song's details and the parts it has, refusing a part without a difficulty."""
        self._details = details
        self._levels = {
            name: self._NOT_PLAYED if level is None else level
            for name, level in details.difficulty.levels(parts).items()
        }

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
            "rating": details.rating_number,
            "song_length": round(length_s * 1000),
            "preview_start_time": round(preview_at_s * 1000),
            "delay": 0,
            "pro_drums": self._levels["drums"] != self._NOT_PLAYED or None,
            "multiplier_note": self._ENERGY_PITCH,
            "hopo_frequency": HOPO_TICKS,
            "diff_band": self._levels["band"],
            **{f"diff_{name}": self._levels[name] for name in self._PARTS},
            "diff_drums_real": self._levels["drums"],
        }
        return "[song]\n" + "".join(f"{key} = {value}\n" for key, value in lines.items() if value is not None)
