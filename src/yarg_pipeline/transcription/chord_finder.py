"""Hears which chord each strum belongs to, and where the same chord comes back."""

from collections.abc import Sequence
from dataclasses import replace

import numpy as np
from numpy.typing import NDArray

from yarg_pipeline.transcription.chord import LOUD_SHARE, Chord, strings_in
from yarg_pipeline.transcription.notes import PlayedNote
from yarg_pipeline.transcription.strum import Strum

Profiles = NDArray[np.float64]
Span = tuple[int, int]


class ChordFinder:
    """Splits strums into stretches that sound alike, and gives those that match the same chord.

    One strum is easily misheard, so a chord changes only when the strums that follow sound different
    enough to be worth it. Stretches that are mostly single notes are left without a chord.
    """

    _PITCHES = 128
    _LONGEST_LISTEN_S = 0.6
    _SHORTEST_OVERLAP_S = 0.03
    _MOST_STRUMS = 80
    # How far before and after a strum its notes may start.
    _STRUCK_WITHIN_S = (0.03, 0.06)
    # A stretch that may not be a chord must match one this well to join it.
    _SURE_LIKENESS = 0.9

    def __init__(self, *, change_cost: float = 0.3, likeness: float = 0.75, chord_share: float = 0.3) -> None:
        """Take how different strums must sound to change chord, and how alike two stretches of one chord are.

        `chord_share` is the share of strums in a stretch that must strike several strings at once.
        """
        self._change_cost = change_cost
        self._likeness = likeness
        self._chord_share = chord_share

    def labelled(self, strums: Sequence[Strum], notes: Sequence[PlayedNote]) -> list[Strum]:
        """Return the strums, each with the chord it is part of, if any."""
        if not strums:
            return []
        profiles = self._profiles(strums, notes)
        are_chords = self._are_chords(strums, notes, profiles)
        spans = self._spans(profiles)
        chordal = [span for span in spans if self._is_chordal(are_chords[slice(*span)])]
        labelled = list(strums)
        for group in self._with_matches(self._alike(chordal, profiles), set(spans) - set(chordal), profiles):
            chord = self._chord(np.sum([profiles[slice(*span)].sum(0) for span in group], axis=0))
            for index in (index for span in group for index in range(*span)):
                labelled[index] = replace(strums[index], chord=chord)
        return labelled

    def _profiles(self, strums: Sequence[Strum], notes: Sequence[PlayedNote]) -> Profiles:
        """Return how strongly each pitch sounds from each strum to the next."""
        starts = np.array([strum.start_s for strum in strums])
        ends = np.minimum(np.append(starts[1:], np.inf), starts + self._LONGEST_LISTEN_S)
        profiles = np.zeros((len(strums), self._PITCHES))
        for note in notes:
            for index in range(int(np.searchsorted(ends, note.start_s)), int(np.searchsorted(starts, note.end_s))):
                overlap_s = min(note.end_s, ends[index]) - max(note.start_s, starts[index])
                if overlap_s > self._SHORTEST_OVERLAP_S:
                    profiles[index, note.pitch] += note.strength * overlap_s / (ends[index] - starts[index])
        return profiles

    def _spans(self, profiles: Profiles) -> list[Span]:
        """Return the stretches that sound alike, which together cost the least in unlikeness and changes."""
        directions = self._normalized(profiles)
        totals = np.vstack([np.zeros(self._PITCHES), np.cumsum(directions, axis=0)])
        costs = np.zeros(len(profiles) + 1)
        begins = np.zeros(len(profiles) + 1, dtype=int)
        for end in range(1, len(costs)):
            options = np.arange(max(0, end - self._MOST_STRUMS), end)
            unlike = (end - options) - np.linalg.norm(totals[end] - totals[options], axis=1)
            total = costs[options] + unlike + self._change_cost
            begins[end], costs[end] = options[total.argmin()], total.min()
        spans: list[Span] = []
        end = len(profiles)
        while end:
            spans.append((int(begins[end]), end))
            end = int(begins[end])
        return spans[::-1]

    def _are_chords(self, strums: Sequence[Strum], notes: Sequence[PlayedNote], ringing: Profiles) -> NDArray[np.bool_]:
        """Return whether each strum strikes more than one string at once, and leaves more than one ringing."""
        struck = np.zeros((len(strums), self._PITCHES))
        starts = np.array([strum.start_s for strum in strums])
        before_s, after_s = self._STRUCK_WITHIN_S
        for note in notes:
            first, last = np.searchsorted(starts, [note.start_s - after_s, note.start_s + before_s])
            struck[first:last, note.pitch] = np.maximum(struck[first:last, note.pitch], note.strength)
        return np.array(
            [
                len(strings_in(together)) > 1 and len(strings_in(held)) > 1
                for together, held in zip(struck, ringing, strict=True)
            ]
        )

    def _is_chordal(self, are_chords: NDArray[np.bool_]) -> bool:
        """Return whether enough strums of a stretch are chords."""
        return bool(are_chords.mean() >= self._chord_share)

    def _with_matches(self, groups: list[list[Span]], others: set[Span], profiles: Profiles) -> list[list[Span]]:
        """Return the chords with the doubtful stretches that sound just like one of them."""
        if not groups:
            return []
        sums = [np.sum([self._normalized(profiles[slice(*span)]).sum(0) for span in group], axis=0) for group in groups]
        directions = self._normalized(np.array(sums))
        for span in sorted(others):
            likeness = directions @ self._normalized(profiles[slice(*span)].sum(0, keepdims=True))[0]
            if likeness.max() >= self._SURE_LIKENESS:
                groups[int(likeness.argmax())].append(span)
        return groups

    def _alike(self, spans: Sequence[Span], profiles: Profiles) -> list[list[Span]]:
        """Gather stretches into chords, joining the two most alike until none are alike enough."""
        groups = [[span] for span in spans]
        sounds = [self._normalized(profiles[slice(*span)]).sum(0) for span in spans]
        while len(groups) > 1:
            directions = self._normalized(np.array(sounds))
            likeness = np.triu(directions @ directions.T, 1)
            first, second = (int(index) for index in np.unravel_index(likeness.argmax(), likeness.shape))
            if likeness[first, second] < self._likeness:
                break
            groups[first] += groups.pop(second)
            sounds[first] = sounds[first] + sounds.pop(second)
        return groups

    def _chord(self, profile: NDArray[np.float64]) -> Chord:
        """Name the chord a pitch profile holds."""
        root = int(np.flatnonzero(profile >= LOUD_SHARE * profile.max())[0])
        return Chord(root, tuple(pitch - root for pitch in strings_in(profile) if pitch > root))

    @staticmethod
    def _normalized(rows: Profiles) -> Profiles:
        """Return each row at the same overall size."""
        result: Profiles = rows / np.maximum(np.linalg.norm(rows, axis=1, keepdims=True), 1e-9)
        return result
