"""Splits words into the syllables they are sung in."""

import re
from itertools import pairwise

from pyphen import Pyphen


class Syllabifier:
    """Splits English words with a hyphenation dictionary. A hyphen already in a word is always a split.

    The dictionary is made for the ends of printed lines, so it leaves some splits out, such as o-cean. A piece
    with more than one vowel sound is split again, between them.
    """

    _DROPPED_G = re.compile(r"in'(?=\W*$)", re.IGNORECASE)

    _SILENT_END = re.compile(r"(?<=[^\Waeiouy])(?:e|(?<![td])ed|(?<![sxz])(?<!ch)(?<!sh)es)(?=\W*$)", re.IGNORECASE)
    _VOWELS = re.compile(r"eye|[aeiou]+|(?<=[^\Waeiou])y", re.IGNORECASE)
    # Letters that start a syllable together.
    _TOGETHER = re.compile(r"(?:[bcfgkp][lr]|[dt]r|[cpstw]h|qu)$", re.IGNORECASE)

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
            found = str(self._dictionary.inserted(word)).split("-")
            return [syllable for piece in found for syllable in self._vowel_split(piece)]
        whole = str(self._dictionary.inserted(self._DROPPED_G.sub("ing", word)))
        return re.sub(r"ing(?=\W*$)", "in'", whole).split("-")

    def _vowel_split(self, word: str) -> list[str]:
        """Return part of a word split before the consonant that leads into each vowel sound after the first."""
        silent = self._SILENT_END.search(word)
        vowels = list(self._VOWELS.finditer(word, 0, silent.start() if silent else len(word)))
        edges = [0]
        for before, after in pairwise(vowels):
            between = word[before.end() : after.start()]
            led_by = 2 if self._TOGETHER.search(between) else 1
            edges.append(max(before.end(), after.start() - led_by))
        return [word[start:end] for start, end in pairwise([*edges, len(word)])]
