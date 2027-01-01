"""Tells a kick that is struck from a low sound that only swells."""

from collections.abc import Sequence
from pathlib import Path

import numpy as np

from yarg_pipeline.audio.loudness import Loudness
from yarg_pipeline.audio.onsets import Onset


class ClickGate:
    """Passes the kicks whose beater clicks. A kick played backwards, or a deep hum, has the body but no click."""

    _BODY_HZ = (35, 130)
    _CLICK_HZ = (1500, 6000)
    _BODY_SPAN_S = (-0.03, 0.05)
    _CLICK_SPAN_S = (-0.03, 0.03)
    _BODY_LENGTH_S = 0.02
    _CLICK_LENGTH_S = 0.01

    def __init__(self, stem: Path, *, max_below_usual_db: float) -> None:
        """Take a kick stem, and how much weaker than usual a click may be for the loudness of its kick."""
        self._body = Loudness(stem, self._BODY_HZ)
        self._click = Loudness(stem, self._CLICK_HZ)
        self._max_below_usual_db = max_below_usual_db

    def passed(self, onsets: Sequence[Onset]) -> list[Onset]:
        """Return the onsets that are struck."""
        clicks_db = [self._click_db(onset.time_s) for onset in onsets]
        if not clicks_db:
            return []
        least_db = float(np.median(clicks_db)) - self._max_below_usual_db
        return [onset for onset, click_db in zip(onsets, clicks_db, strict=True) if click_db >= least_db]

    def _click_db(self, time_s: float) -> float:
        """Return how loud a kick's click is beside its body, so that soft kicks are judged fairly."""
        click_db = self._click.peak_db(time_s, self._CLICK_SPAN_S, length_s=self._CLICK_LENGTH_S)
        return click_db - self._body.peak_db(time_s, self._BODY_SPAN_S, length_s=self._BODY_LENGTH_S)
