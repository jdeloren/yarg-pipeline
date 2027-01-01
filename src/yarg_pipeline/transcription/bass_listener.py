"""Hears a bass straight from its stem: when a note starts, and at what pitch."""

from collections.abc import Sequence
from itertools import pairwise
from pathlib import Path

import numpy as np
import soundfile as sf
from numpy.typing import NDArray
from scipy.signal import butter, find_peaks, sosfiltfilt

from yarg_pipeline.transcription.pitch_follower import HeldPitch, PitchFollower
from yarg_pipeline.transcription.strum import Strum


class BassListener:
    """Finds one note at a time. A new pitch is a new note however softly it comes; the same pitch must be struck."""

    _FRAMES_PER_S = 200
    # The body of a note gets louder only when it is struck. Its overtones also flicker as it rings.
    _BODY_HZ = (60, 400)
    # Its upper body flickers a little too, so a climb there counts for only this share.
    _UPPER_BODY_HZ = (120, 700)
    _UPPER_BODY_SHARE = 0.5
    _COMPARED_S = 0.04
    _EDGE_S = 0.01
    _SILENCE_POWER = 1e-7
    # How long before the pitch settles its stroke can be.
    _STROKE_REACH_S = 0.06
    _SHORTEST_S = 0.06
    # Sound this far below a stroke is a tail, not a note.
    _TAIL_DB = 12
    # A repeat brings a note back to within this of its loudest, and keeps sounding for this long.
    _FULL_DB = 8
    _KEPT_S = 0.1
    _OCTAVE = 12

    def __init__(self, stem: Path, *, min_stroke_db: float, fastest_picking_s: float) -> None:
        """Read a stem. A stroke makes it this much louder, and of any closer than the fastest picking one counts."""
        self._min_stroke_db = min_stroke_db
        self._fastest_picking_s = fastest_picking_s
        audio, self._rate = sf.read(stem, always_2d=True, dtype="float32")
        self._audio: NDArray[np.float32] = audio.mean(1)
        self._times_s = np.arange(0, len(self._audio) / self._rate, 1 / self._FRAMES_PER_S)

    def listen(self) -> list[Strum]:
        """Return the notes played, each until its pitch ends or the next note starts."""
        energy = self._energy(self._BODY_HZ)
        levels_db = self._level_db(energy, 0)
        upper_climbs_db = self._UPPER_BODY_SHARE * self._climb_db(self._energy(self._UPPER_BODY_HZ))
        climbs_db = np.maximum(self._climb_db(energy), upper_climbs_db)
        strokes_s = self._strokes_s(climbs_db)
        upper_strokes_s = strokes_s[np.isin(strokes_s, self._times_s[upper_climbs_db >= self._min_stroke_db])]
        follower = PitchFollower(self._audio, self._rate)
        struck = [
            (note, held.start_s if index == 0 else note.start_s)
            for held in follower.held_pitches()
            for index, note in enumerate(self._struck(held, strokes_s, levels_db))
        ]
        measured = [
            note._replace(pitch=follower.pitch_between(min(note.start_s, settled_s), note.end_s))
            for note, settled_s in struck
            if note.start_s in upper_strokes_s or not follower.is_rumble_between(note.start_s, note.end_s)
        ]
        loudest_db = max(climbs_db.max(initial=0), self._min_stroke_db)
        return [
            Strum(note.start_s, note.end_s, (note.pitch,), self._force(climbs_db, note.start_s, loudest_db))
            for note in self._joined(measured, strokes_s)
        ]

    def _strokes_s(self, climbs_db: NDArray[np.float64]) -> NDArray[np.float64]:
        """Return when the stem gets louder all at once."""
        gap = round(self._fastest_picking_s * self._FRAMES_PER_S)
        peaks, _ = find_peaks(np.pad(climbs_db, 1), height=self._min_stroke_db, distance=gap)
        strokes_s: NDArray[np.float64] = self._times_s[peaks - 1]
        return strokes_s

    def _struck(
        self, held: HeldPitch, strokes_s: NDArray[np.float64], levels_db: NDArray[np.float64]
    ) -> list[HeldPitch]:
        """Return the notes in a held pitch: one from its start, and one from each later stroke."""
        after_s = strokes_s - held.start_s
        near = strokes_s[(after_s > -self._STROKE_REACH_S) & (after_s < self._fastest_picking_s)]
        start_s = float(near[np.abs(near - held.start_s).argmin()]) if len(near) else held.start_s
        again = strokes_s[
            (strokes_s >= start_s + self._fastest_picking_s) & (strokes_s < held.end_s - self._SHORTEST_S)
        ]
        starts_s = [start_s, *(float(time_s) for time_s in again if self._is_repeat(held, time_s, levels_db))]
        if len(starts_s) > 1 and not len(near) and self._is_tail(start_s, starts_s[1], levels_db):
            starts_s = starts_s[1:]
        return [HeldPitch(first, last, held.pitch) for first, last in pairwise([*starts_s, held.end_s])]

    def _is_repeat(self, held: HeldPitch, stroke_s: float, levels_db: NDArray[np.float64]) -> bool:
        """Return whether a stroke is about as loud as the pitch gets and keeps sounding.

        A noise made as the string is let go does one or neither.
        """
        first, stroke, later = (
            round(time_s * self._FRAMES_PER_S) for time_s in (held.start_s, stroke_s, stroke_s + self._KEPT_S)
        )
        is_full = levels_db[stroke] > levels_db[first : stroke + 1].max() - self._FULL_DB
        is_kept = levels_db[min(later, len(levels_db) - 1)] > levels_db[stroke] - self._TAIL_DB
        return bool(is_full and is_kept)

    def _is_tail(self, start_s: float, stroke_s: float, levels_db: NDArray[np.float64]) -> bool:
        """Return whether the sound before a stroke is too faint beside it to be a note."""
        first, stroke = (round(time_s * self._FRAMES_PER_S) for time_s in (start_s, stroke_s))
        before = levels_db[first : max(first + 1, stroke - round(self._COMPARED_S * self._FRAMES_PER_S))]
        return bool(before.max() < levels_db[min(stroke, len(levels_db) - 1)] - self._TAIL_DB)

    def _joined(self, notes: Sequence[HeldPitch], strokes_s: NDArray[np.float64]) -> list[HeldPitch]:
        """Return the notes with any that only ring on joined to the one before.

        A note never struck rings on if it keeps the pitch, or seems to leap an octave, as a fading note does.
        """
        joined: list[HeldPitch] = []
        for note in notes:
            is_same = bool(joined) and (note.pitch - joined[-1].pitch) % self._OCTAVE == 0
            if is_same and note.start_s not in strokes_s:
                joined[-1] = joined[-1]._replace(end_s=note.end_s)
                continue
            if joined:
                joined[-1] = joined[-1]._replace(end_s=min(joined[-1].end_s, note.start_s))
            joined.append(note)
        return joined

    def _force(self, climbs_db: NDArray[np.float64], start_s: float, loudest_db: float) -> float:
        """Return how hard a note is struck, from 0 to 1."""
        frame = min(round(start_s * self._FRAMES_PER_S), len(climbs_db) - 1)
        return float(np.clip(climbs_db[frame] / loudest_db, 0, 1))

    def _energy(self, band_hz: tuple[int, int]) -> NDArray[np.float64]:
        """Return the running total of a band's energy."""
        band = butter(4, band_hz, "band", fs=self._rate, output="sos")
        return np.concatenate([[0.0], np.cumsum(sosfiltfilt(band, self._audio) ** 2)])

    def _level_db(self, energy: NDArray[np.float64], first_s: float) -> NDArray[np.float64]:
        """Return how loud a band is over the compared time, starting this long after each frame."""
        edges = [
            np.clip(((self._times_s + offset_s) * self._rate).astype(int), 0, len(self._audio))
            for offset_s in (first_s, first_s + self._COMPARED_S)
        ]
        power = np.maximum(energy[edges[1]] - energy[edges[0]], 0) / (self._COMPARED_S * self._rate)
        level_db: NDArray[np.float64] = 10 * np.log10(power + self._SILENCE_POWER)
        return level_db

    def _climb_db(self, energy: NDArray[np.float64]) -> NDArray[np.float64]:
        """Return how much louder a band is just after each frame than just before it."""
        return self._level_db(energy, 0) - self._level_db(energy, -self._EDGE_S - self._COMPARED_S)
