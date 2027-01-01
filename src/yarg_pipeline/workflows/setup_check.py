"""Checks that a machine has what the pipeline needs."""

from collections.abc import Iterator
from dataclasses import dataclass

from yarg_pipeline.config import Config
from yarg_pipeline.separation.uvr import Uvr


@dataclass(frozen=True)
class Requirement:
    """Something the pipeline needs, and whether it is there."""

    name: str
    is_found: bool


class SetupCheck:
    """Looks for the programs and models named in the settings."""

    def __init__(self, settings: Config) -> None:
        """Take the settings to check."""
        self._settings = settings

    def requirements(self) -> Iterator[Requirement]:
        """Yield each requirement as it is checked."""
        reaper, cli, models = self._settings.reaper.exe, self._settings.uvr.cli, self._settings.models
        yield Requirement(f"REAPER: {reaper}", reaper.is_file())
        yield Requirement(f"UVR command line: {cli}", cli.is_file())
        if magma := self._settings.magma:
            yield Requirement(f"Magma compiler: {magma.compiler}", magma.compiler.is_file())
            yield Requirement(f"Onyx: {magma.onyx}", magma.onyx.is_file())
        for use, model in models.items():
            yield Requirement(f"{use} model: {model.model}", cli.is_file() and Uvr(cli).has_model(model))
