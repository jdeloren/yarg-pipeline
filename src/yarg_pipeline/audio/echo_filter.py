"""Leaves out the second, weaker peak that one hit can make."""

from collections.abc import Iterable

from yarg_pipeline.audio.onsets import Onset


class EchoFilter:
    """Passes the hits that are not echoes: far weaker than one just before. Two strong hits both pass."""

    def __init__(self, *, within_s: float, max_share: float) -> None:
        """Take how soon after a hit an echo comes, and the most strength it has as a share of that hit's."""
        self._within_s = within_s
        self._max_share = max_share

    def passed(self, onsets: Iterable[Onset]) -> list[Onset]:
        """Return the onsets that are hits of their own."""
        kept: list[Onset] = []
        for onset in sorted(onsets):
            last = kept[-1] if kept else None
            if (
                last is None
                or onset.time_s - last.time_s > self._within_s
                or onset.strength > self._max_share * last.strength
            ):
                kept.append(onset)
        return kept
