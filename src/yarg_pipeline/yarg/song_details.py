"""What a song is, as the game shows it."""

from collections.abc import Collection, Mapping
from pathlib import Path
from typing import Annotated, ClassVar, Literal

from pydantic import Field

from yarg_pipeline.config import Settings
from yarg_pipeline.errors import PipelineError

Text = Annotated[str, Field(min_length=1)]
Tier = Annotated[int, Field(ge=0, le=6)]
Decibels = Annotated[float, Field(ge=-20, le=20)]
Rating = Literal["family friendly", "supervision recommended", "mature"]


class Difficulty(Settings):
    """How hard each part is, from 0 to 6, as the song list shows it. A charted part must have one."""

    guitar: Tier | None = None
    bass: Tier | None = None
    drums: Tier | None = None
    keys: Tier | None = None
    vocals: Tier | None = None
    band: Tier

    _PARTS: ClassVar[Mapping[str, str]] = {
        "guitar": "PART GUITAR",
        "bass": "PART BASS",
        "drums": "PART DRUMS",
        "keys": "PART KEYS",
        "vocals": "PART VOCALS",
    }

    def levels(self, parts: Collection[str]) -> dict[str, int | None]:
        """Return how hard each part and the band is, with nothing for a part the song does not have."""
        levels: dict[str, int | None] = {"band": self.band}
        for name, part in self._PARTS.items():
            levels[name] = getattr(self, name) if part in parts else None
            if part in parts and levels[name] is None:
                raise PipelineError(f"{part} needs a difficulty: add {name} to [difficulty] in the song file")
        return levels


class Volume(Settings):
    """How far to turn each sound up, or down if negative, in decibels. 6 is twice as strong.

    The game does not make a part louder for whoever plays it; it only cuts the part's sound when they miss.
    So an instrument that is faint in the recording is turned up here, to be heard by who plays it.
    """

    guitar: Decibels = 0
    bass: Decibels = 0
    drums: Decibels = 0
    vocals: Decibels = 0
    backing: Decibels = 0


class SongDetails(Settings):
    """What a song is, who made it, and who charted it.

    `cover` is a picture, its path taken from the folder of the file these are in. The song list plays the song
    from `preview_at_s`, in seconds into its audio, or from its first chorus. `rating` says who it is
    suitable for, and `singer` picks who sings on stage in Rock Band.
    """

    title: Text
    artist: Text
    album: Text
    year: Annotated[int, Field(ge=1000, le=9999)]
    genre: Text
    track: Annotated[int, Field(ge=1)] | None = None
    charter: Text
    cover: Path | None = None
    preview_at_s: Annotated[float, Field(ge=0)] | None = None
    rating: Rating | None = None
    singer: Literal["male", "female"] = "male"
    difficulty: Difficulty
    volume: Volume = Volume()

    _RATING_NUMBERS: ClassVar[Mapping[Rating, int]] = {
        "family friendly": 1,
        "supervision recommended": 2,
        "mature": 3,
    }

    @property
    def rating_number(self) -> int | None:
        """The number the games know the rating by."""
        return self._RATING_NUMBERS[self.rating] if self.rating else None
