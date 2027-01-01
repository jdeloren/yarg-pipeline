"""The lead vocals of a song, heard from its stem and its timed words."""

from collections.abc import Sequence
from dataclasses import replace
from itertools import pairwise
from pathlib import Path

import numpy as np
from numpy.typing import NDArray
from scipy.ndimage import median_filter

from yarg_pipeline.charting.grid import Grid
from yarg_pipeline.charting.profile import VocalsProfile
from yarg_pipeline.charting.vocal_part import SungNote, VocalPart
from yarg_pipeline.charting.voice_timer import VoiceTimer
from yarg_pipeline.charting.word_fitter import WordFitter
from yarg_pipeline.charting.word_splitter import WordSplitter
from yarg_pipeline.errors import PipelineError
from yarg_pipeline.lyrics.lyric_aligner import SungSyllable
from yarg_pipeline.transcription.pitch_tracker import PitchTracker

Step = tuple[int, int, int]


class Vocals:
    """A lead vocal part, waiting for its pitches to be heard in a stem."""

    track = "PART VOCALS"
    grid = Grid((1,))

    _STEADYING_FRAMES = 9
    _SHORTEST_NOTE_S = 0.06
    _LONGEST_NOTE_S = 8
    _CARRIED_ON = WordSplitter.CARRIED_ON
    _VOWELS = "aeiou"
    # The share of a syllable that must have a pitch for it to be believed.
    _LEAST_PITCHED = 0.15
    _LONGEST_TAIL_S = 0.15
    # A syllable this long after the letters before it, with no break between, was heard late.
    _LONG_JOIN_S = 0.5
    # A note this many semitones from the middle of those this near it was heard an octave out.
    _OCTAVE_SLIP = 9
    _NOTES_AROUND = 4

    def __init__(self, stem: Path, syllables: Sequence[SungSyllable], profile: VocalsProfile) -> None:
        """Take the stem, when each syllable is sung in it and the charting choices."""
        self._stem = stem
        self._syllables = sorted(syllables, key=lambda syllable: syllable.start_s)
        self._profile = profile

    def listen(self) -> VocalPart:
        """Return a note for each syllable, and more where its pitch moves and stays."""
        if not self._syllables:
            raise PipelineError("there are no words to sing")
        tracker, timer = PitchTracker(self._stem), VoiceTimer(self._stem)
        syllables = self._started(tracker, timer)
        sung: list[SungNote] = []
        for syllable, end_s in zip(syllables, self._ends_s(syllables, timer), strict=True):
            pitches = tracker.pitches(syllable.start_s, end_s)
            # Something spoken, whispered or sung over another note has no clear pitch, so it keeps the last one.
            is_clear = np.count_nonzero(~np.isnan(pitches)) >= self._LEAST_PITCHED * len(pitches)
            steps = self._steps(pitches) if is_clear else []
            steps = steps or [(0, 0, sung[-1].pitch if sung else 60)]
            starts = [syllable.start_s, *(syllable.start_s + first * tracker.FRAME_S for first, _, _ in steps[1:])]
            sung += [
                SungNote(start_s, stop_s, pitch, self._CARRIED_ON if index else syllable.text, syllable.line)
                for index, (start_s, stop_s, (_, _, pitch)) in enumerate(
                    zip(starts, [*starts[1:], end_s], steps, strict=True)
                )
            ]
        fitter = WordFitter(self._SHORTEST_NOTE_S, self._profile.split_at_note_changes)
        return VocalPart(tuple(fitter.fitted(self._joined(self._without_octave_slips(sung)))))

    def _joined(self, sung: Sequence[SungNote]) -> list[SungNote]:
        """Return the notes with any that only carries on the pitch before it made part of that one."""
        joined: list[SungNote] = []
        for note in sung:
            if joined and note.text == self._CARRIED_ON and note.pitch == joined[-1].pitch:
                joined[-1] = replace(joined[-1], end_s=note.end_s)
            else:
                joined.append(note)
        return joined

    def _without_octave_slips(self, sung: Sequence[SungNote]) -> list[SungNote]:
        """Return the notes with any heard an octave from those around it moved back among them."""
        pitches = np.array([note.pitch for note in sung])
        reach = self._NOTES_AROUND
        usual = [float(np.median(pitches[max(0, index - reach) : index + reach + 1])) for index in range(len(sung))]
        steadied: list[SungNote] = []
        for note, around in zip(sung, usual, strict=True):
            # Within a syllable, the note before says more than those around.
            near = steadied[-1].pitch if steadied and note.text == self._CARRIED_ON else around
            is_slip = abs(note.pitch - near) >= self._OCTAVE_SLIP
            steadied.append(
                replace(note, pitch=note.pitch - 12 * (1 if note.pitch > near else -1)) if is_slip else note
            )
        return steadied

    def _started(self, tracker: PitchTracker, timer: VoiceTimer) -> list[SungSyllable]:
        """Return the syllables, each starting where the voice does and not where the model heard its letter."""
        started = []
        heard = self._heard(timer)
        for before, syllable in zip([None, *heard], heard, strict=False):
            start_s = timer.started_s(before, syllable)
            if before and self._is_tail(before, syllable):
                start_s = max(syllable.start_s, syllable.end_s - self._LONGEST_TAIL_S)
            elif start_s is None:
                start_s = self._joined_s(before, syllable, tracker) if before else syllable.start_s
            started.append(syllable.model_copy(update={"start_s": start_s}))
        return started

    def _heard(self, timer: VoiceTimer) -> list[SungSyllable]:
        """Return the syllables with those the model hardly heard moved to where the voice comes in for them."""
        heard = list(self._syllables)
        for index, (syllable, after) in enumerate(pairwise(self._syllables)):
            found_s = timer.found_s(syllable, after)
            if found_s is not None:
                heard[index] = syllable.model_copy(update={"start_s": found_s, "end_s": found_s})
        return heard

    def _is_tail(self, before: SungSyllable, syllable: SungSyllable) -> bool:
        """Return whether a syllable is only the last consonants of a word, which cannot be held."""
        return before.text.endswith("-") and not set(syllable.text.lower()) & {*self._VOWELS, "y"}

    def _joined_s(self, before: SungSyllable, syllable: SungSyllable, tracker: PitchTracker) -> float:
        """Return when a syllable starts that the voice runs on into.

        The model is exact unless a long vowel starts it. Then it starts where the pitch last moved.
        """
        is_long = syllable.start_s - before.end_s > self._LONG_JOIN_S
        if not is_long or syllable.text[0].lower() not in self._VOWELS:
            return syllable.start_s
        steps = self._steps(tracker.pitches(before.end_s, syllable.start_s))
        return before.end_s + steps[-1][0] * tracker.FRAME_S if len(steps) > 1 else syllable.start_s

    def _ends_s(self, syllables: Sequence[SungSyllable], timer: VoiceTimer) -> list[float]:
        """Return when each syllable stops: when the voice does, or the next begins."""
        latest = [after.start_s for _, after in pairwise(syllables)]
        latest.append(syllables[-1].start_s + self._LONGEST_NOTE_S)
        return [
            min(
                limit_s,
                max(
                    timer.stopped_s(syllable.start_s, min(limit_s, syllable.start_s + self._LONGEST_NOTE_S)),
                    syllable.end_s if timer.is_singing(syllable.end_s) else syllable.start_s,
                    syllable.start_s + self._SHORTEST_NOTE_S,
                ),
            )
            for syllable, limit_s in zip(syllables, latest, strict=True)
        ]

    def _steps(self, pitches: NDArray[np.float64]) -> list[Step]:
        """Return the pitches a syllable holds, each with the frames it lasts: first, one past the last, pitch."""
        frames = np.flatnonzero(~np.isnan(pitches))
        if not len(frames):
            return []
        heard = pitches[frames]
        steady = np.rint(median_filter(heard, size=self._STEADYING_FRAMES, mode="nearest"))
        edges = [0, *(np.flatnonzero(np.diff(steady)) + 1).tolist(), len(frames)]
        while len(edges) > 2 and (passing := self._passing_edge(edges, heard)):
            edges.remove(passing)
        return [
            (int(frames[first]), int(frames[last - 1]) + 1, round(float(np.median(heard[first:last]))))
            for first, last in pairwise(edges)
        ]

    def _passing_edge(self, edges: Sequence[int], heard: NDArray[np.float64]) -> int | None:
        """Return the edge to remove next: beside the shortest run if it is too short, or between two too alike."""
        runs = [(first, last, float(np.median(heard[first:last]))) for first, last in pairwise(edges)]
        shortest = min(range(len(runs)), key=lambda index: runs[index][1] - runs[index][0])
        first, last, pitch = runs[shortest]
        if (last - first) * PitchTracker.FRAME_S < self._profile.min_slide_time:
            beside = [
                (abs(runs[index][2] - pitch), index) for index in (shortest - 1, shortest + 1) if 0 <= index < len(runs)
            ]
            return edges[max(shortest, min(beside)[1])]
        moves = [(abs(after[2] - before[2]), after[0]) for before, after in pairwise(runs)]
        smallest, edge = min(moves)
        return edge if smallest < self._profile.min_slide_distance else None
