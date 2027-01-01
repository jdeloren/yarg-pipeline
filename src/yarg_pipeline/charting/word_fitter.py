"""Fits the parts of each word to the notes it is sung on."""

from collections.abc import Sequence
from dataclasses import dataclass, replace

from yarg_pipeline.charting.vocal_part import SungNote
from yarg_pipeline.charting.word_splitter import WordSplitter


@dataclass(frozen=True)
class WordFitter:
    """Gives each note of a word its own part of it, and each part time to be sung."""

    shortest_note_s: float
    split_at_note_changes: bool

    def fitted(self, sung: Sequence[SungNote]) -> list[SungNote]:
        """Return the notes, word by word."""
        return [note for word in self._words(sung) for note in self._split(self._playable(self._changed(word)))]

    def _words(self, sung: Sequence[SungNote]) -> list[list[SungNote]]:
        """Return the notes of each word. A part ending in a hyphen is followed by another of its word."""
        words: list[list[SungNote]] = []
        is_within = False
        for note in sung:
            if note.text == WordSplitter.CARRIED_ON and words:
                words[-1].append(note)
                continue
            if is_within:
                words[-1].append(note)
            else:
                words.append([note])
            is_within = note.text.endswith("-")
        return words

    def _changed(self, word: Sequence[SungNote]) -> list[SungNote]:
        """Return a word with each part starting where the note changes to its own, if the last part ran into it."""
        notes: list[SungNote] = []
        for note in word:
            runs_on = bool(notes) and notes[-1].text == WordSplitter.CARRIED_ON and notes[-1].pitch == note.pitch
            if runs_on and note.text != WordSplitter.CARRIED_ON:
                notes[-1] = replace(note, start_s=notes[-1].start_s)
            else:
                notes.append(note)
        return notes

    def _playable(self, word: Sequence[SungNote]) -> list[SungNote]:
        """Return a word without any part too brief to sing.

        The letters of such a part and the next were heard too close together. So the next starts where the note
        changes, or if it does not, the two are sung as one.
        """
        notes = list(word)
        index = 0
        while index + 1 < len(notes):
            brief, after = notes[index], notes[index + 1]
            is_part = brief.text.endswith("-") and after.text != WordSplitter.CARRIED_ON
            if not is_part or after.start_s - brief.start_s >= self.shortest_note_s:
                index += 1
            elif index + 2 < len(notes) and notes[index + 2].text == WordSplitter.CARRIED_ON:
                change = notes[index + 2]
                notes[index : index + 3] = [
                    replace(after, start_s=brief.start_s, text=brief.text),
                    replace(change, text=after.text),
                ]
            else:
                notes[index : index + 2] = [replace(after, start_s=brief.start_s, text=brief.text[:-1] + after.text)]
        return notes

    def _split(self, word: Sequence[SungNote]) -> list[SungNote]:
        """Return a word of one part split over its notes."""
        is_one_part = all(note.text == WordSplitter.CARRIED_ON for note in word[1:])
        if not self.split_at_note_changes or not is_one_part:
            return list(word)
        pieces = WordSplitter().pieces(word[0].text, len(word))
        return [replace(note, text=text) for note, text in zip(word, pieces, strict=True)]
