"""Keeps what sits in the middle of a stereo recording."""

from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.signal import istft, stft

from yarg_pipeline.errors import PipelineError


class CenterFilter:
    """Takes a lead guitar out of a stem it shares with others, which are usually spread to the sides."""

    _WINDOW = 4096
    _OVERLAP = 3072
    # How alike the two sides must be for a sound to start counting as central, and over what range it fades in.
    _LEAST_ALIKE = 0.6
    _FADE = 0.3
    _SILENCE = 1e-12

    def __init__(self, stem: Path) -> None:
        """Take a stereo stem."""
        self._stem = stem

    def write(self, out: Path) -> None:
        """Write the middle of the stem to a new audio file."""
        if out.exists():
            raise PipelineError(f"{out} already exists")
        audio, rate = sf.read(self._stem, always_2d=True, dtype="float32")
        if audio.shape[1] != 2:
            raise PipelineError(f"{self._stem} is not stereo, so nothing sits in its middle")
        left, right = (
            stft(side, rate, nperseg=self._WINDOW, noverlap=self._OVERLAP)[2] for side in (audio[:, 0], audio[:, 1])
        )
        alike = 2 * np.real(left * np.conj(right)) / (np.abs(left) ** 2 + np.abs(right) ** 2 + self._SILENCE)
        share = np.clip((alike - self._LEAST_ALIKE) / self._FADE, 0, 1)
        _, center = istft((left + right) / 2 * share, rate, nperseg=self._WINDOW, noverlap=self._OVERLAP)
        sf.write(out, center[: len(audio)], rate, subtype="FLOAT")
