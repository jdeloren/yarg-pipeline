"""Machine-specific settings, read from yarg-pipeline.toml."""

import tomllib
from pathlib import Path

from pydantic import BaseModel, ConfigDict, ValidationError

from yarg_pipeline.errors import PipelineError

DEFAULT_FILE = Path("yarg-pipeline.toml")
EXAMPLE_FILE = "yarg-pipeline.example.toml"


class _Settings(BaseModel):
    """Frozen settings that refuse misspelled keys."""

    model_config = ConfigDict(frozen=True, extra="forbid")


class SeparationModel(_Settings):
    """A model UVR can run, and the folder it is installed in."""

    models_dir: Path
    method: str
    model: str


class UvrSettings(_Settings):
    """Where UVR's command line is."""

    cli: Path


class ReaperSettings(_Settings):
    """Where REAPER is."""

    exe: Path


class ModelSettings(_Settings):
    """The model used for each kind of split."""

    stems: SeparationModel
    kit: SeparationModel


class Config(_Settings):
    """Everything in the settings file."""

    uvr: UvrSettings
    models: ModelSettings
    reaper: ReaperSettings


def load(path: Path = DEFAULT_FILE) -> Config:
    """Read and validate the settings file."""
    if not path.is_file():
        raise PipelineError(f"{path} not found. Copy {EXAMPLE_FILE} to {path} and edit it.")
    try:
        return Config.model_validate(tomllib.loads(path.read_text(encoding="utf-8")))
    except (tomllib.TOMLDecodeError, ValidationError) as error:
        raise PipelineError(f"{path} is not valid: {error}") from error
