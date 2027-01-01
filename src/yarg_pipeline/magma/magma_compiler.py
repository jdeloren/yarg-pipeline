"""Compiles songs with Magma."""

import subprocess
from pathlib import Path

from yarg_pipeline.errors import PipelineError


class MagmaCompiler:
    """Magma's command line, which checks a chart by Rock Band's own rules and compiles it."""

    _PROBLEM = "ERROR: "
    _REMARKS = ("WARNING: ", "NOTIFY: ")

    def __init__(self, exe: Path) -> None:
        """Take the compiler's place."""
        self._exe = exe

    def compile(self, project: Path, target: Path) -> list[str]:
        """Compile a project, and return what Magma remarked on."""
        try:
            # It finds its own files only from the folder it is in.
            run = subprocess.run(
                [str(self._exe), str(project.resolve()), str(target.resolve())],
                cwd=self._exe.parent,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                check=False,
                encoding="utf-8",
                errors="replace",
            )
        except OSError as error:
            raise PipelineError(f"Magma could not be started: {error}") from error
        lines = [line.strip() for line in run.stdout.splitlines()]
        if run.returncode or not target.is_file():
            problems = [line.removeprefix(self._PROBLEM) for line in lines if line.startswith(self._PROBLEM)]
            raise PipelineError("Magma refused the song:\n" + "\n".join(problems or lines[-5:]))
        return [line for line in lines if line.startswith(self._REMARKS)]
