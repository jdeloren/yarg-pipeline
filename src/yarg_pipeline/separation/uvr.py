"""Splits audio into stems with UVR 6's command line."""

import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from yarg_pipeline.config import SeparationModel
from yarg_pipeline.errors import PipelineError


class Uvr:
    """UVR 6, run through its command line."""

    # UVR names its files "1_<song>_(Drums).wav".
    _STEM_SUFFIX = re.compile(r"_\((?P<stem>[^()]+)\)$")
    # UVR does not find files whose names use some scripts, so it gets a copy with this name.
    _PLAIN_NAME = "audio"
    # Separated stems can peak above full scale; float keeps them unclipped.
    _UNCLIPPED_WAV = "wav_type_set=32-bit Float"

    def __init__(self, cli: Path) -> None:
        """Take the path of UVR's command line."""
        self._cli = cli

    def separate(self, model: SeparationModel, audio: Path, out: Path) -> dict[str, Path]:
        """Split `audio` into `<out>/<stem>.wav` files, returned by stem name."""
        if not audio.is_file():
            raise PipelineError(f"{audio} not found")
        if out.exists() and any(out.iterdir()):
            raise PipelineError(f"{out} is not empty; choose a new folder")
        out.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory() as plain:
            copy = shutil.copyfile(audio, Path(plain) / f"{self._PLAIN_NAME}{audio.suffix}")
            self._run(self._separate_command(model, copy, out.resolve()))
        for file in sorted(out.glob("*.wav")):
            if match := self._STEM_SUFFIX.search(file.stem):
                file.rename(out / f"{match['stem'].lower()}.wav")
        return find_stems(out)

    def has_model(self, model: SeparationModel) -> bool:
        """Ask UVR whether a model is ready to use."""
        listed = subprocess.run(
            [str(self._cli), "--models-dir", str(model.models_dir), "list-models"],
            capture_output=True,
            check=False,
            encoding="utf-8",
            errors="replace",
        )
        return model.model in {line.split("  [")[0].strip() for line in listed.stdout.splitlines()}

    def _separate_command(self, model: SeparationModel, audio: Path, out: Path) -> list[str]:
        """Return the command for one split, from UVR's default settings."""
        where = [str(self._cli), "--models-dir", str(model.models_dir), "separate"]
        how = ["--method", model.method, "--model", model.model, "--defaults"]
        result = ["--format", "WAV", "--set", self._UNCLIPPED_WAV, "--output", str(out)]
        return [*where, *how, *result, str(audio)]

    @staticmethod
    def _run(command: list[str]) -> None:
        """Run UVR, showing its progress."""
        try:
            subprocess.run(command, check=True)
        except (OSError, subprocess.CalledProcessError) as error:
            raise PipelineError(f"UVR could not split the audio: {error}") from error


def find_stems(folder: Path) -> dict[str, Path]:
    """Return the stems a split wrote to a folder, by name."""
    stems = {file.stem: file for file in sorted(folder.glob("*.wav"))}
    if not stems:
        raise PipelineError(f"no stems in {folder}")
    return stems
