"""Finishes the details Magma writes of a song."""

import re
from collections.abc import Collection, Mapping
from typing import ClassVar

from yarg_pipeline.errors import PipelineError
from yarg_pipeline.midi import HOPO_TICKS
from yarg_pipeline.yarg.song_details import SongDetails


class SongListing:
    """The text of a CON file's `songs.dta`, made from Magma's, which leaves some of it blank."""

    ENCODING = "latin-1"
    _NO_RATING = 4
    _NAMES: ClassVar[Mapping[str, str]] = {"drums": "drum"}
    # A number well inside each level from 0 to 6, as games differ on where one ends and the next starts.
    _RANKS: ClassVar[Mapping[str, tuple[int, ...]]] = {
        "guitar": (70, 157, 198, 244, 300, 371, 450),
        "bass": (67, 158, 204, 260, 328, 400, 470),
        "drums": (62, 137, 164, 210, 293, 396, 480),
        "vocals": (66, 153, 198, 250, 316, 390, 470),
        "keys": (76, 182, 240, 298, 356, 414, 480),
        "band": (81, 189, 229, 255, 279, 318, 400),
    }

    def __init__(self, details: SongDetails, parts: Collection[str]) -> None:
        """Take a song's details and the parts it has."""
        self._details = details
        self._levels = details.difficulty.levels(parts)

    def finish(self, text: str, name: str, *, turn_up_db: float) -> str:
        """Return Magma's text with the rest filled in, for a song whose files go by a name.

        Every sound is turned up, to make up for sound written quieter.
        """
        volumes = re.search(r"'vols'\s*\(([^)]*)\)", text)
        turned_up = " ".join(f"{turn_up_db:.2f}" for _ in volumes[1].split()) if volumes else ""
        rating = self._details.rating_number or self._NO_RATING
        charter = self._details.charter.replace('"', "\\q")
        sound = f"('hopo_threshold' {HOPO_TICKS}) ('mute_volume' -96) ('mute_volume_vocals' -12)"
        changes = {
            r"^\s*\(\s*'song'": f"(\n   '{name}'",
            r'"songs/[^"]*"': f'"songs/{name}/{name}"',
            r"\('vocal_parts'": f"{sound}\n      ('vocal_parts'",
            r"'vols'\s*\([^)]*\)": f"'vols' ({turned_up})",
            r"\('rating' \d+\)": f"('rating' {rating})",
            r"\('song_id' \d+\)": f"('song_id' '{name}') ('author' \"{charter}\")",
        }
        for part, level in self._levels.items():
            rank = self._NAMES.get(part, part)
            changes[rf"\('{rank}' \d+\)"] = f"('{rank}' {0 if level is None else self._RANKS[part][level]})"
        for found, instead in changes.items():
            if not (match := re.search(found, text)):
                raise PipelineError(f"Magma's details of the song are not as expected: no {found}")
            text = text[: match.start()] + instead + text[match.end() :]
        return text
