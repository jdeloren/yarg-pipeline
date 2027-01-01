"""The kinds of music Magma knows."""

import re
from collections.abc import Mapping
from dataclasses import dataclass
from typing import ClassVar, Self


@dataclass(frozen=True)
class Genre:
    """A genre and the kind of it a song is, by Magma's names."""

    name: str
    kind: str

    _KINDS: ClassVar[Mapping[str, str]] = {
        "alternative": "alternative",
        "blues": "classic",
        "classical": "classical",
        "classicrock": "classicrock",
        "country": "traditionalfolk",
        "emo": "emo",
        "fusion": "fusion",
        "glam": "glam",
        "grunge": "grunge",
        "hiphoprap": "hiphop",
        "indierock": "indierock",
        "inspirational": "inspirational",
        "jazz": "other",
        "jrock": "jrock",
        "latin": "latin",
        "metal": "metal",
        "new_wave": "new_wave",
        "novelty": "novelty",
        "numetal": "numetal",
        "poprock": "pop",
        "popdanceelectronic": "electronica",
        "prog": "progrock",
        "punk": "classic",
        "rbsoulfunk": "rhythmandblues",
        "reggaeska": "reggae",
        "rock": "rock",
        "southernrock": "southernrock",
        "world": "world",
        "other": "other",
    }
    _NOT_A_LETTER: ClassVar[re.Pattern[str]] = re.compile(r"[^a-z]")

    @classmethod
    def closest_to(cls, text: str) -> Self:
        """Return the genre of that name, one that includes it, the nearest one it includes, or else "other"."""
        wanted = cls._NOT_A_LETTER.sub("", text.lower())
        names = {cls._NOT_A_LETTER.sub("", name): name for name in cls._KINDS}
        wider = [name for name in names if wanted and wanted in name]
        narrower = sorted((name for name in names if name in wanted), key=len, reverse=True)
        plain = wanted if wanted in names else next(iter([*wider, *narrower]), "other")
        return cls(names[plain], cls._KINDS[names[plain]])
