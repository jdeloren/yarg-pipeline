"""Writes the sound files Magma takes."""

from math import gcd
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.signal import resample_poly

from yarg_pipeline.yarg.song_audio import SongAudio
from yarg_pipeline.yarg.song_sound import SongSound


class MagmaAudio:
    """Writes stems as WAV files.

    A stem can peak above full scale, where a WAV file would cut it off. So each is written quieter, for
    the game to turn back up. Magma itself only turns sound down.
    """

    QUIETER_DB = 6
    _VOICE_RATE = 16000

    def __init__(self, audio: SongAudio) -> None:
        """Take what mixes the stems into place."""
        self._audio = audio

    def write_track(self, name: str, folder: Path, sound: SongSound) -> Path:
        """Write one of Magma's tracks to a folder, and return its file."""
        mix, rate = self._audio.mix(sound)
        target = folder / f"{name}.wav"
        sf.write(target, mix * 10 ** (-self.QUIETER_DB / 20), rate, subtype="PCM_24")
        return target

    def write_voice(self, target: Path, sound: SongSound) -> None:
        """Write the voice that moves the singer's lips."""
        mix, rate = self._audio.mix(sound)
        common = gcd(rate, self._VOICE_RATE)
        voice = resample_poly(mix.mean(axis=1), self._VOICE_RATE // common, rate // common)
        sf.write(target, np.clip(voice, -1, 1), self._VOICE_RATE, subtype="PCM_16")
