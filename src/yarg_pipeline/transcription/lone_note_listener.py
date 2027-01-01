"""Hears a stem's notes as one note at a time, as a bass is mostly played."""

from collections.abc import Iterable, Sequence

from yarg_pipeline.transcription.notes import PlayedNote
from yarg_pipeline.transcription.strum import Strum


class LoneNoteListener:
    """Takes the strongest of notes that start together, or the clear note it is an overtone of.

    Any other note below it is only still ringing.
    """

    # How far above a note its first overtones sound: one and two octaves, and the fifth and third between.
    _OVERTONES = (0, 12, 19, 24, 28)

    def __init__(self, *, together_s: float, clear_share: float = 0.6) -> None:
        """Take how close notes that start together are, and how strong the lowest must be against the strongest."""
        self._together_s = together_s
        self._clear_share = clear_share

    def listen(self, notes: Iterable[PlayedNote]) -> list[Strum]:
        """Return the notes played, in order."""
        groups: list[list[PlayedNote]] = []
        for note in sorted(notes, key=lambda note: note.start_s):
            if groups and note.start_s - groups[-1][0].start_s < self._together_s:
                groups[-1].append(note)
            else:
                groups.append([note])
        return [self._played(group) for group in groups]

    def _played(self, group: Sequence[PlayedNote]) -> Strum:
        """Return the note that was played of some heard together."""
        strongest = max(group, key=lambda note: note.strength)
        sources = [
            note
            for note in group
            if strongest.pitch - note.pitch in self._OVERTONES
            and note.strength >= self._clear_share * strongest.strength
        ]
        played = min(sources, key=lambda note: note.pitch)
        return Strum(group[0].start_s, played.end_s, (played.pitch,), strongest.strength)
