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
    _CARRIED_ON = "+"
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
        tracker = PitchTracker(self._stem)
        sung: list[SungNote] = []
        for syllable, end_s in zip(self._syllables, self._ends_s(tracker), strict=True):
            steps = self._steps(tracker.pitches(syllable.start_s, end_s))
            # Something spoken or whispered has no pitch of its own, so it keeps the last one.
            steps = steps or [(0, 0, sung[-1].pitch if sung else 60)]
            starts = [syllable.start_s, *(syllable.start_s + first * tracker.FRAME_S for first, _, _ in steps[1:])]
            sung += [
                SungNote(start_s, stop_s, pitch, self._CARRIED_ON if index else syllable.text, syllable.line)
                for index, (start_s, stop_s, (_, _, pitch)) in enumerate(
                    zip(starts, [*starts[1:], end_s], steps, strict=True)
                )
            ]
        return VocalPart(tuple(self._without_octave_slips(sung)))

    def _without_octave_slips(self, sung: Sequence[SungNote]) -> list[SungNote]:
        """Return the notes with any heard an octave from those around it moved back among them."""
        pitches = np.array([note.pitch for note in sung])
        reach = self._NOTES_AROUND
        usual = [float(np.median(pitches[max(0, index - reach) : index + reach + 1])) for index in range(len(sung))]
        return [
            replace(note, pitch=note.pitch - 12 * (1 if note.pitch > around else -1))
            if abs(note.pitch - around) >= self._OCTAVE_SLIP
            else note
            for note, around in zip(sung, usual, strict=True)
        ]

    def _ends_s(self, tracker: PitchTracker) -> list[float]:
        """Return when each syllable stops: when the voice does, or the next begins."""
        latest = [after.start_s for _, after in pairwise(self._syllables)]
        latest.append(self._syllables[-1].start_s + self._LONGEST_NOTE_S)
        return [
            min(
                limit_s,
                max(
                    tracker.sung_until(syllable.start_s, min(limit_s, syllable.start_s + self._LONGEST_NOTE_S)),
                    syllable.end_s,
                    syllable.start_s + self._SHORTEST_NOTE_S,
                ),
            )
            for syllable, limit_s in zip(self._syllables, latest, strict=True)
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
        if (last - first) * PitchTracker.FRAME_S < self._profile.min_slide_s:
            beside = [
                (abs(runs[index][2] - pitch), index) for index in (shortest - 1, shortest + 1) if 0 <= index < len(runs)
            ]
            return edges[max(shortest, min(beside)[1])]
        moves = [(abs(after[2] - before[2]), after[0]) for before, after in pairwise(runs)]
        smallest, edge = min(moves)
        return edge if smallest < self._profile.min_slide_semitones else None
