"""Hears when a voice starts and stops a syllable, going by how loud it is."""

from pathlib import Path

import numpy as np

from yarg_pipeline.audio.loudness import Loudness
from yarg_pipeline.lyrics.lyric_aligner import SungSyllable


class VoiceTimer:
    """Corrects when syllables start, and says when they stop.

    The speech model says when a letter is heard, which for a long vowel can be well after it starts. So a
    syllable starts where the voice came back after its last break, if that is earlier. It stops where the voice
    drops away. A voice that only fades is still singing, however unclear its pitch.
    """

    _VOICE_HZ = (80, 1000)
    _LENGTH_S = 0.03
    _STEP_S = 0.01
    # The voice has stopped if it is this far below how it goes on.
    _BREAK_DB = 12
    _SOON_S = (0.0, 0.2)
    # A break is a fall this sudden, or silence this far below the loudest singing. A shorter one is a consonant.
    _FALL_S = 0.06
    _BACK_DB = 8
    _SILENCE_BELOW_DB = 25
    _LOUD_PERCENTILE = 95
    _SHORTEST_BREAK_S = 0.08
    # A syllable the model is less sure of than this was hardly heard, and can be anywhere before the next.
    _HARDLY_HEARD = 0.05

    def __init__(self, stem: Path) -> None:
        """Measure a vocal stem."""
        self._voice = Loudness(stem, self._VOICE_HZ)
        levels_db = [self._level_db(time_s) for time_s in np.arange(0, self._voice.length_s, self._LENGTH_S)]
        self._silence_db = float(np.percentile(levels_db, self._LOUD_PERCENTILE)) - self._SILENCE_BELOW_DB

    def started_s(self, before: SungSyllable | None, syllable: SungSyllable) -> float | None:
        """Return when a syllable starts, or None if the voice ran on into it without a break.

        One that starts with a consonant the voice is not in, such as an s, starts where the model heard it.
        """
        level_db = max(self._level_db(syllable.start_s), self._level_db(syllable.start_s + self._LENGTH_S))
        if level_db < self._voice.peak_db(syllable.start_s, self._SOON_S, length_s=self._LENGTH_S) - self._BREAK_DB:
            return syllable.start_s
        earliest_s = before.end_s if before else 0.0
        steps = int(max(0.0, syllable.start_s - earliest_s) / self._STEP_S)
        for step in range(steps + 1):
            time_s = syllable.start_s - step * self._STEP_S
            if self._level_db(time_s) < level_db - self._BREAK_DB:
                return min(time_s + self._STEP_S, syllable.start_s)
        return None

    def found_s(self, syllable: SungSyllable, after: SungSyllable) -> float | None:
        """Return when a syllable the model hardly heard is sung: the last time the voice came in before the next.

        None if the model heard it, or the voice did not come in again.
        """
        if syllable.sureness >= self._HARDLY_HEARD:
            return None
        levels_db = self._levels_db(syllable.start_s, after.start_s)
        reach = round(self._FALL_S / self._STEP_S)
        came_in = [
            index
            for index in range(reach, len(levels_db) - reach)
            if levels_db[index] >= self._silence_db
            and levels_db[index] - min(levels_db[index - reach : index]) >= self._BREAK_DB
        ]
        if not came_in:
            return None
        first = came_in[-1]
        while levels_db[first - 1] >= levels_db[came_in[-1]] - self._BREAK_DB / 2:
            first -= 1
        return syllable.start_s + first * self._STEP_S

    def is_singing(self, time_s: float) -> bool:
        """Return whether the voice is heard at a moment."""
        return self._level_db(time_s) >= self._silence_db

    def stopped_s(self, start_s: float, latest_s: float) -> float:
        """Return when a voice under way stops: where it falls suddenly or into silence, and stays down."""
        levels_db = self._levels_db(start_s, latest_s)
        reach = round(self._FALL_S / self._STEP_S)
        index = next((i for i, level_db in enumerate(levels_db) if level_db >= self._silence_db), len(levels_db))
        while index < len(levels_db):
            before_db = max(levels_db[max(0, index - reach) : index + 1])
            if levels_db[index] >= max(self._silence_db, before_db - self._BREAK_DB):
                index += 1
                continue
            enough_db = max(self._silence_db, before_db - self._BACK_DB)
            back = next((i for i in range(index, len(levels_db)) if levels_db[i] >= enough_db), None)
            if back is None or (back - index) * self._STEP_S >= self._SHORTEST_BREAK_S:
                return start_s + index * self._STEP_S
            index = back
        return latest_s if levels_db and index == len(levels_db) and max(levels_db) >= self._silence_db else start_s

    def _levels_db(self, start_s: float, end_s: float) -> list[float]:
        """Return how loud the voice is at each step of a stretch."""
        return [self._level_db(time_s) for time_s in np.arange(start_s, end_s, self._STEP_S)]

    def _level_db(self, time_s: float) -> float:
        """Return how loud the voice is around a moment."""
        return self._voice.level_db(time_s - self._LENGTH_S / 2, self._LENGTH_S)
