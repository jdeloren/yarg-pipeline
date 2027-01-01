"""Keeps chord changes out of strums too quick for the hand to move between."""

from collections.abc import Sequence
from dataclasses import dataclass, replace

from yarg_pipeline.transcription.strum import Strum


@dataclass(frozen=True)
class QuickRuns:
    """Lets the chord change only on the beat within a run of strums closer than `min_change_s`.

    The strum just before such a change is left out, which gives the hand time to move.
    """

    min_change_s: float = 0.15

    _ON_BEAT: float = 0.01

    def playable(self, strums: Sequence[Strum], beats: Sequence[float]) -> list[Strum]:
        """Return the strums, given the beat of each, with every change of chord in reach."""
        kept: list[Strum] = []
        for strum, beat in zip(strums, beats, strict=True):
            before = kept[-1] if kept else None
            is_quick = before is not None and strum.start_s - before.start_s < self.min_change_s
            if before is None or not is_quick or not before.chord or not strum.chord or before.chord == strum.chord:
                kept.append(strum)
            elif abs(beat - round(beat)) < self._ON_BEAT:
                kept[-1] = strum
            else:
                kept.append(replace(strum, chord=before.chord, pitches=before.pitches))
        return kept
