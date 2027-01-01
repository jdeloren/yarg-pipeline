"""What was found out about a song."""

import re
from dataclasses import dataclass
from pathlib import Path

from yarg_pipeline.errors import PipelineError


@dataclass(frozen=True)
class Cover:
    """A picture of an album's front, and the kind of file it is."""

    data: bytes
    suffix: str

    def write(self, target: Path) -> Path:
        """Write the picture beside a name, and return the file."""
        file = target.with_suffix(self.suffix)
        if file.exists():
            raise PipelineError(f"{file} already exists")
        file.write_bytes(self.data)
        return file


@dataclass(frozen=True)
class FoundSong:
    """A song on the album it came from. What is not known is None."""

    title: str
    artist: str
    album: str | None = None
    source: str = "what you typed"
    year: int | None = None
    genre: str | None = None
    track: int | None = None
    cover: Cover | None = None
    is_compilation: bool = False

    @staticmethod
    def plain(name: str) -> str:
        """Return a name as it is compared: without case, marks, or a note in brackets such as a version."""
        name = re.sub(r"[(\[].*?[)\]]", " ", name.casefold()).replace("&", " and ")
        return " ".join(re.findall(r"\w+", name))
