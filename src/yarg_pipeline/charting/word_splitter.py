"""Splits the text of a word over the notes it is sung on."""

import re


class WordSplitter:
    """Gives each note of a one-syllable word its own piece, such as sma-ll, or fl-y where no consonant follows.

    A consonant that can be held has its own piece if there are notes enough, such as wo-r-ld.
    """

    CARRIED_ON = "+"
    _AFTER_VOWEL = re.compile(
        r"(.*?(?:eye|[aeiou]+)(?:r(?=[^\Waeiouy]))?|[^\Waeiou]+y)(?=[^\Waeiou])(.+)", re.IGNORECASE
    )
    _BEFORE_VOWEL = re.compile(r"(.*[^\Waeiouy])([aeiouy]+\W*)", re.IGNORECASE)

    _BETWEEN_VOWELS = re.compile(r"(.*[aeiou])([aeiou]h)", re.IGNORECASE)
    _HELD_CONSONANT = re.compile(r"(.*[aeiouy])([lmnr])(?!\2)([^\Waeiouy].*)", re.IGNORECASE)

    def pieces(self, word: str, count: int) -> list[str]:
        """Return the text of each of a word's notes. Notes past the last piece carry it on."""
        if count < 2:
            return [word]
        held = self._HELD_CONSONANT.fullmatch(word) if count > 2 else None
        if held:
            return [f"{held[1]}-", f"{held[2]}-", held[3]] + [self.CARRIED_ON] * (count - 3)
        splits = (self._BETWEEN_VOWELS, self._AFTER_VOWEL, self._BEFORE_VOWEL)
        match = next((found for split in splits if (found := split.fullmatch(word))), None)
        named = [f"{match[1]}-", match[2]] if match else [word]
        return named + [self.CARRIED_ON] * (count - len(named))
