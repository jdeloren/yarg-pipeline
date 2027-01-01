"""The file an author keeps a song's details in."""

import json
import tomllib
from collections.abc import Mapping
from pathlib import Path
from typing import ClassVar

from pydantic import ValidationError

from yarg_pipeline.errors import PipelineError
from yarg_pipeline.yarg.song_details import SongDetails

Known = str | int | None


class SongSheet:
    """Reads the file, and writes one to fill in."""

    _HEADING = (
        "# What the song is, as the game shows it. Lines that start with # are still to fill in, or can be left out.\n"
    )
    _NOTES: ClassVar[Mapping[str, str]] = {
        "title": "",
        "artist": "",
        "album": "the one the song first came out on",
        "year": "when that came out",
        "genre": "",
        "track": "its place on the album; can be left out",
        "charter": "who made the chart; a usual one can go in yarg-pipeline.toml",
        "cover": "a .png or .jpg beside this file; can be left out",
        "preview_at_s": "where the song list starts playing, in seconds into the song; its first chorus if left out",
        "rating": '"family friendly", "supervision recommended" or "mature"',
        "singer": '"male" or "female", on stage in Rock Band; male if left out',
    }
    _PARTS = ("guitar", "bass", "drums", "keys", "vocals", "band")
    _SOUNDS = ("guitar", "bass", "drums", "vocals", "backing")

    def __init__(self, file: Path) -> None:
        """Take the file's place."""
        self._file = file

    def read(self) -> SongDetails:
        """Return the details, with the cover's path made whole, or say what is missing."""
        try:
            details = SongDetails.model_validate(tomllib.loads(self._file.read_text(encoding="utf-8")))
        except ValidationError as error:
            wrong = "; ".join(f"{'.'.join(map(str, item['loc']))}: {item['msg'].lower()}" for item in error.errors())
            raise PipelineError(f"{self._file} is not finished: {wrong}") from error
        except (OSError, tomllib.TOMLDecodeError) as error:
            raise PipelineError(f"{self._file} is not a usable song file: {error}") from error
        if details.cover is None:
            return details
        return details.model_copy(update={"cover": self._file.parent / details.cover})

    def write(self, known: Mapping[str, Known]) -> list[str]:
        """Write the file with what is known, and return the names of what is still to fill in."""
        if self._file.exists():
            raise PipelineError(f"{self._file} already exists")
        lines = [self._line(name, known.get(name), note) for name, note in self._NOTES.items()]
        difficulty = ["", "[difficulty]  # how hard each part is, from 0 to 6; every charted part needs one"]
        difficulty += [f"# {name} = 3" for name in self._PARTS]
        volume = ["", "[volume]  # decibels to turn a sound up, if it is too faint to play along to; can be left out"]
        volume += [f"# {name} = 0" for name in self._SOUNDS]
        text = "\n".join([self._HEADING, *lines, *difficulty, *volume, ""])
        self._file.write_text(text, encoding="utf-8", newline="\n")
        needed = [name for name, field in SongDetails.model_fields.items() if field.is_required()]
        return [name for name in needed if known.get(name) is None]

    @staticmethod
    def _line(name: str, value: Known, note: str) -> str:
        """Return the line for one detail, as a comment if it is not known."""
        setting = f"# {name} =" if value is None else f"{name} = {json.dumps(value, ensure_ascii=False)}"
        return f"{setting}  # {note}" if note else setting
