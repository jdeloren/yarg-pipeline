"""Leaves out strings merely brushed, or still ringing, between the strums of a chord."""

from collections.abc import Sequence

import numpy as np
from numpy.typing import NDArray

from yarg_pipeline.transcription.chord import strings_in
from yarg_pipeline.transcription.notes import PlayedNote
from yarg_pipeline.transcription.strum import Strum


class BrushFilter:
    """Passes the strums a listener would count.

    A strum is a brush if it starts far less sound than a chord strummed close by. That is only so where
    chords are strummed: a riff is passed whole. So is long, steady strumming, whose lighter strokes are part
    of the rhythm, and any strum that changes the chord.
    """

    # How far before and after a strum its notes may start.
    _STRUCK_WITHIN_S = (0.05, 0.08)
    # A note held longer than this starts no more sound.
    _LONGEST_COUNTED_S = 0.3
    _CLOSE_S = 0.5
    _ROUNDING_S = 0.04
    _PASSAGE_S = 2.6
    # A note that ended within this time of a strum was still ringing.
    _JUST_BEFORE_S = 0.1
    _LEAST_CHANGE_SOUND = 0.2
    _STEADY_REACH_S = 4.0
    _SHORTEST_STEADY_S = 7.2
    _STEADY_SHARE = 0.8
    _LEAST_OF_PACE = 0.6
    _PITCHES = 128
    _FEWEST_STRUMS = 3
    _QUICK_GAP_PERCENTILE = 25

    def __init__(self, *, min_share: float, chord_share: float, same_stroke_s: float) -> None:
        """Take how much sound a strum must start, as a share of the chords near it, and the quickest picking.

        `chord_share` is the share of a passage's strums that must be chords for it to be strummed.
        """
        self._chord_share = chord_share
        self._min_share = min_share
        self._same_stroke_s = same_stroke_s

    def passed(self, strums: Sequence[Strum], notes: Sequence[PlayedNote]) -> list[Strum]:
        """Return the strums that are not brushes, and only the strongest of any too close to be two."""
        separate = self._separate(strums)
        if not separate:
            return []
        starts = np.array([strum.start_s for strum in separate])
        struck = [self._struck(start_s, notes) for start_s in starts]
        sounds = np.array([self._sound(together) for together in struck])
        chords = np.where([len(self._strings(together)) > 1 for together in struck], sounds, 0)
        return [
            strum
            for index, strum in enumerate(separate)
            if sounds[index] >= self._min_share * self._loudest_near(index, starts, chords)
            or not self._is_strummed(starts[index], starts, chords > 0)
            or self._is_steady(starts[index], starts)
            or self._is_change(starts[index], struck[index], notes)
        ]

    def _separate(self, strums: Sequence[Strum]) -> list[Strum]:
        """Return the strums in order, keeping the strongest of those within one stroke."""
        kept: list[Strum] = []
        for strum in sorted(strums, key=lambda strum: strum.start_s):
            if kept and strum.start_s - kept[-1].start_s < self._same_stroke_s:
                kept[-1] = max(kept[-1], strum, key=lambda strum: strum.strength)
            else:
                kept.append(strum)
        return kept

    def _struck(self, start_s: float, notes: Sequence[PlayedNote]) -> list[PlayedNote]:
        """Return the notes a strum starts."""
        before_s, after_s = self._STRUCK_WITHIN_S
        return [note for note in notes if start_s - before_s <= note.start_s < start_s + after_s]

    def _strings(self, struck: Sequence[PlayedNote]) -> set[int]:
        """Return the pitches of the strings that notes which start together are on."""
        if not struck:
            return set()
        profile = np.zeros(self._PITCHES)
        for note in struck:
            profile[note.pitch] = max(profile[note.pitch], note.strength)
        return set(strings_in(profile))

    def _is_change(self, start_s: float, struck: Sequence[PlayedNote], notes: Sequence[PlayedNote]) -> bool:
        """Return whether a strum sounds a new chord: two strings or more at pitches not already ringing."""
        before_s, _ = self._STRUCK_WITHIN_S
        ringing = {
            note.pitch
            for note in notes
            if note.start_s < start_s - before_s and note.end_s > start_s - self._JUST_BEFORE_S
        }
        return len(self._strings(struck) - ringing) > 1 and self._sound(struck) >= self._LEAST_CHANGE_SOUND

    def _is_strummed(self, start_s: float, starts: NDArray[np.float64], are_chords: NDArray[np.bool_]) -> bool:
        """Return whether enough of the strums around a time are chords."""
        return bool(are_chords[np.abs(starts - start_s) <= self._PASSAGE_S].mean() >= self._chord_share)

    def _sound(self, notes: Sequence[PlayedNote]) -> float:
        """Return how much sound notes start: stronger, longer and more of them make more."""
        return sum(note.strength * min(note.end_s - note.start_s, self._LONGEST_COUNTED_S) for note in notes)

    def _loudest_near(self, index: int, starts: NDArray[np.float64], sounds: NDArray[np.float64]) -> float:
        """Return the most sound a chord close to a strum starts."""
        near = np.abs(starts - starts[index]) <= self._CLOSE_S + self._ROUNDING_S
        return float(sounds[near].max())

    def _is_steady(self, start_s: float, starts: NDArray[np.float64]) -> bool:
        """Return whether a time is within long, steady strumming: at its middle, its start or its end.

        A short picked run is as regular, but does not last.
        """
        reach_s = self._STEADY_REACH_S
        spans = ((-reach_s, reach_s), (0, 2 * reach_s), (-2 * reach_s, 0))
        apart_s = np.abs(starts - start_s)
        nearest_s = float(apart_s[apart_s > 0].min(initial=np.inf))
        return any(
            self._is_filled(starts[(starts >= start_s + first_s) & (starts <= start_s + last_s)], nearest_s)
            for first_s, last_s in spans
        )

    def _is_filled(self, starts: NDArray[np.float64], nearest_s: float) -> bool:
        """Return whether strums fill a stretch at their own quickest pace, and a gap this small keeps to it."""
        if len(starts) < self._FEWEST_STRUMS:
            return False
        pace_s = float(np.percentile(np.diff(starts), self._QUICK_GAP_PERCENTILE))
        length_s = max(starts[-1] - starts[0], self._SHORTEST_STEADY_S)
        fills = (len(starts) - 1) * pace_s >= self._STEADY_SHARE * length_s
        return bool(fills and nearest_s >= self._LEAST_OF_PACE * pace_s)
