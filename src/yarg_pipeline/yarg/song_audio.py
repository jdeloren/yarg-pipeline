"""Makes the audio of a song folder from a song's stems."""

from collections.abc import Sequence
from pathlib import Path

import numpy as np
import soundfile as sf
from numpy.typing import NDArray

from yarg_pipeline.errors import PipelineError


class SongAudio:
    """Mixes stems into files that start with the chart, a count-in before the song, and all last as long."""

    _CHANNELS = 2
    _FADE_S = 0.01
    _LARGEST_FILE = 0.3
    _BLOCK_S = 1

    def __init__(self, *, lead_in_s: float, length_s: float) -> None:
        """Take how long the chart runs before the song starts, and how long it runs in all."""
        self._lead_in_s = lead_in_s
        self._length_s = length_s

    def write(self, target: Path, stems: Sequence[Path], clicks: Sequence[tuple[float, Path]] = ()) -> None:
        """Mix stems into an Ogg file, with a sound at each time of a count-in."""
        sounds = [(self._lead_in_s, stem) for stem in stems] + list(clicks)
        mix, rate = self._mix(sounds)
        fade = int(self._FADE_S * rate)
        mix[-fade:] *= np.linspace(1, 0, fade, dtype="float32")[:, None]
        block = int(self._BLOCK_S * rate)
        # Written in pieces, as the encoder overflows when given a whole song.
        with sf.SoundFile(
            target, "w", rate, self._CHANNELS, format="OGG", subtype="VORBIS", compression_level=self._LARGEST_FILE
        ) as file:
            for start in range(0, len(mix), block):
                file.write(mix[start : start + block])

    def _mix(self, sounds: Sequence[tuple[float, Path]]) -> tuple[NDArray[np.float32], int]:
        """Return sounds added together, each at its time, and their sample rate."""
        rate = sf.info(sounds[0][1]).samplerate
        mix = np.zeros((round(self._length_s * rate), self._CHANNELS), dtype="float32")
        for start_s, path in sounds:
            sound, own_rate = sf.read(path, dtype="float32", always_2d=True)
            if own_rate != rate:
                raise PipelineError(f"{path} plays at {own_rate} Hz, not {rate} Hz like the rest of the song")
            start = round(start_s * rate)
            room = mix[start : start + len(sound)]
            room += sound[: len(room), : self._CHANNELS]
        return mix, rate
