"""What a song is, as the game shows it."""

from pathlib import Path
from typing import Annotated, Literal

from pydantic import Field

from yarg_pipeline.config import Settings

Text = Annotated[str, Field(min_length=1)]
Tier = Annotated[int, Field(ge=0, le=6)]
Rating = Literal["family friendly", "supervision recommended", "mature"]


class Difficulty(Settings):
    """How hard each part is, from 0 to 6, as the song list shows it. A charted part must have one."""

    guitar: Tier | None = None
    bass: Tier | None = None
    drums: Tier | None = None
    keys: Tier | None = None
    vocals: Tier | None = None
    band: Tier


class SongDetails(Settings):
    """What a song is, who made it, and who charted it.

    `cover` is a picture, its path taken from the folder of the file these are in. The song list plays the song
    from `preview_at_s`, in seconds into its audio, or from its first chorus. `rating` says who it is
    suitable for.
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
    difficulty: Difficulty
