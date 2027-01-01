"""Splits words into the syllables they are sung in."""

import re

from pyphen import Pyphen


class Syllabifier:
    """Splits English words with a hyphenation dictionary. A hyphen already in a word is always a split."""

    _DROPPED_G = re.compile(r"in'(?=\W*$)", re.IGNORECASE)

    def __init__(self) -> None:
        """Load the dictionary."""
        self._dictionary = Pyphen(lang="en_US")

    def split(self, word: str) -> list[str]:
        """Return a word's syllables, all but the last ending in a hyphen."""
        parts = [syllable for part in word.split("-") if part for syllable in self._dictionary_split(part)]
        return [*(f"{part}-" for part in parts[:-1]), *parts[-1:]]

    def _dictionary_split(self, word: str) -> list[str]:
        """Return the syllables of a word without hyphens, reading walkin' as walking."""
        if not self._DROPPED_G.search(word):
            return str(self._dictionary.inserted(word)).split("-")
        whole = str(self._dictionary.inserted(self._DROPPED_G.sub("ing", word)))
        return re.sub(r"ing(?=\W*$)", "in'", whole).split("-")
