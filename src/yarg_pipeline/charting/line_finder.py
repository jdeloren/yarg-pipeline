"""Finds the musical lines in what parts play: the places an energy phrase could take, and how good each is."""

from collections.abc import Container, Sequence
from math import log2
from statistics import mean

from yarg_pipeline.charting.energy_plan import Span
from yarg_pipeline.charting.played_part import PlayedPart
from yarg_pipeline.charting.profile import EnergyProfile


class LineFinder:
    """Finds lines that one part plays, or that several play together.

    A line starts and ends where the music pauses, or at a bar line in a part that never does. So it is as long
    as the music makes it, and a single note is one if it is held. A singer's lines are the sung phrases.
    """

    _BEATS_PER_BAR = 4
    # A line ends at least this much before the next note, so that the note is clearly not in it.
    _SHORT_BEATS = 1 / 16
    _SHORTEST_NOTE_BEATS = 1 / 4
    _FIRST_NOTE_BEATS = 1
    _HELD_BEATS = 2
    _PAUSE_WORTH = 1.0
    _SECTION_WORTH = 0.5
    _BAR_WORTH = 0.25
    _BUSY_WORTH = 0.25
    _MOST_BUSY = 2.0
    _LENGTH_WORTH = 0.25

    def __init__(self, profile: EnergyProfile, crashes: Container[float], sections: Container[float]) -> None:
        """Take the beats where a kick and crash land together, and where sections start."""
        self._profile = profile
        self._crashes = crashes
        self._sections = sections

    def lines(self, parts: Sequence[PlayedPart]) -> dict[Span, float]:
        """Return every line that all of some parts play, with how good a phrase of energy it would be."""
        if parts[0].sung_phrases:
            spans = set(parts[0].sung_phrases)
        else:
            starts = sorted({start for part in parts for start in self._starts(part)})
            ends = sorted({end for part in parts for end in self._ends(part)})
            shortest, longest = self._profile.shortest_length, self._profile.longest_length
            spans = {Span(start, end) for start in starts for end in ends if shortest <= end - start <= longest}
        return {span: self._worth(parts, span) for span in spans if all(self._is_line(part, span) for part in parts)}

    def _starts(self, part: PlayedPart) -> list[float]:
        """Return the notes a line could start on."""
        return [beat for beat in part.hardest if part.pause_before(beat) > 0 or beat % self._BEATS_PER_BAR == 0]

    def _ends(self, part: PlayedPart) -> list[float]:
        """Return when a line could end: with a note before a pause or a bar line."""
        ends = []
        for beat, length, following in zip(part.hardest, part.lengths, [*part.hardest[1:], float("inf")], strict=True):
            if part.pause_before(following) > 0 or following % self._BEATS_PER_BAR == 0:
                ends.append(min(beat + max(length, self._SHORTEST_NOTE_BEATS), following - self._SHORT_BEATS))
        return ends

    def _is_line(self, part: PlayedPart, span: Span) -> bool:
        """Return whether a part plays enough in a span, in every difficulty, from its start."""
        count = part.count(span)
        is_enough = count >= self._profile.min_notes or (count == 1 and part.longest_note(span) >= self._HELD_BEATS)
        is_prompt = bool(part.sung_phrases) or part.starts_with(span, self._FIRST_NOTE_BEATS)
        return is_enough and is_prompt and part.is_played(span)

    def _worth(self, parts: Sequence[PlayedPart], span: Span) -> float:
        """Return how good a phrase a line would be. Nothing here is needed, and everything counts a little."""
        pauses = mean(part.pause_before(edge) for part in parts for edge in (span.start, span.end))
        busy = min(part.busyness(span) for part in parts)
        return (
            self._PAUSE_WORTH * pauses
            + self._profile.crash_pull * (span.start in self._crashes)
            + self._SECTION_WORTH * (span.start in self._sections)
            + self._BAR_WORTH * (span.start % self._BEATS_PER_BAR == 0)
            + self._BUSY_WORTH * min(busy, self._MOST_BUSY)
            - self._LENGTH_WORTH * abs(log2(span.length / self._profile.usual_length))
        )
