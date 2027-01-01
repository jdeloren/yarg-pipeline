"""What one of a song's sound files is mixed from."""

from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class SongSound:
    """Stems that play from the start of the song, sounds at times of their own, and how far to turn them up."""

    stems: Sequence[Path]
    clicks: Sequence[tuple[float, Path]] = ()
    turn_up_db: float = 0
