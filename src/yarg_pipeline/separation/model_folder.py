"""The folder UVR keeps its models in."""

import hashlib
import json
import re
import shutil
from pathlib import Path

from yarg_pipeline.errors import PipelineError


class ModelFolder:
    """A UVR models folder that downloaded models can be added to."""

    _WEIGHTS = Path("MDX_Net_Models")
    _CONFIGS = _WEIGHTS / "model_data" / "mdx_c_configs"
    _REGISTER = _WEIGHTS / "model_data" / "model_data.json"
    # UVR knows a model by the MD5 of its last 10,000 KiB.
    _FINGERPRINT_BYTES = 10_000 * 1024
    # Only a Roformer's config divides the spectrum into bands.
    _ROFORMER_KEY = re.compile(r"^\s+(freqs_per_bands|num_bands)\s*:", re.MULTILINE)

    def __init__(self, path: Path) -> None:
        """Take the folder, which need not exist yet."""
        self._path = path

    def install(self, weights: Path, config: Path, *, sha256: str | None = None) -> str:
        """Copy a model in and register it. Return the name UVR knows it by.

        If its publisher gives a SHA-256, a download that does not match it is refused.
        """
        for file in (weights, config):
            if not file.is_file():
                raise PipelineError(f"{file} not found")
        found = self._sha256(weights)
        if sha256 and found != sha256.lower():
            raise PipelineError(f"{weights} is damaged or not the file expected: its SHA-256 is {found}")
        self._copy(weights, self._path / self._WEIGHTS)
        self._copy(config, self._path / self._CONFIGS)
        self._register(weights, config)
        return weights.name

    def _copy(self, file: Path, folder: Path) -> None:
        """Copy a file, refusing to replace a different one or to leave a bad copy."""
        folder.mkdir(parents=True, exist_ok=True)
        target = folder / file.name
        if not target.exists():
            shutil.copy2(file, target)
        if self._sha256(target) != self._sha256(file):
            raise PipelineError(f"{target} is not the same as {file}; move it away and try again")

    def _register(self, weights: Path, config: Path) -> None:
        """Tell UVR which config a model uses."""
        register = self._path / self._REGISTER
        known = json.loads(register.read_text(encoding="utf-8")) if register.is_file() else {}
        is_roformer = bool(self._ROFORMER_KEY.search(config.read_text(encoding="utf-8")))
        known[self._fingerprint(weights)] = {"config_yaml": config.name, "is_roformer": is_roformer}
        register.write_text(json.dumps(known, indent=4), encoding="utf-8")

    def _fingerprint(self, weights: Path) -> str:
        """Return the hash UVR looks a model up by."""
        with weights.open("rb") as file:
            file.seek(max(0, weights.stat().st_size - self._FINGERPRINT_BYTES))
            return hashlib.md5(file.read(), usedforsecurity=False).hexdigest()

    @staticmethod
    def _sha256(path: Path) -> str:
        """Return a file's SHA-256."""
        with path.open("rb") as file:
            return hashlib.file_digest(file, "sha256").hexdigest()
