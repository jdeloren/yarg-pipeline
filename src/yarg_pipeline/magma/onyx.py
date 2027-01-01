"""Opens and packs Rock Band's files with Onyx."""

import subprocess
from pathlib import Path

from yarg_pipeline.errors import PipelineError


class Onyx:
    """Onyx's command line."""

    def __init__(self, exe: Path) -> None:
        """Take its place."""
        self._exe = exe

    def unpack(self, file: Path, folder: Path) -> None:
        """Unpack a compiled song into a new folder."""
        self._run("extract", file, folder)

    def pack(self, folder: Path, target: Path) -> None:
        """Pack a folder into a CON file."""
        self._run("stfs", folder, target)

    def _run(self, command: str, source: Path, target: Path) -> None:
        """Run a command that makes a target from a source."""
        # Onyx finds neither unless it is given the whole path.
        arguments = [str(self._exe), command, str(source.resolve()), "--to", str(target.resolve())]
        try:
            run = subprocess.run(
                arguments,
                stdin=subprocess.DEVNULL,
                capture_output=True,
                check=False,
                encoding="utf-8",
                errors="replace",
            )
        except OSError as error:
            raise PipelineError(f"Onyx could not be started: {error}") from error
        if run.returncode or not target.exists():
            raise PipelineError(f"Onyx could not make {target.name}: {(run.stdout + run.stderr).strip()}")
