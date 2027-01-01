"""Machine-specific settings, read from yarg-pipeline.toml."""

import tomllib
from collections.abc import Mapping
from pathlib import Path

from pydantic import BaseModel, ConfigDict, ValidationError

from yarg_pipeline.errors import PipelineError

DEFAULT_FILE = Path("yarg-pipeline.toml")
EXAMPLE_FILE = "yarg-pipeline.example.toml"


class Settings(BaseModel):
    """Frozen settings that refuse misspelled keys."""

    model_config = ConfigDict(frozen=True, extra="forbid")


class SeparationModel(Settings):
    """A model UVR can run, the folder it is installed in, and what it makes from what.

    `makes` lists the stems wanted from it, and `starts_from` is the stem it splits, or "song".
    """

    models_dir: Path
    method: str
    model: str
    makes: tuple[str, ...]
    starts_from: str = "song"


class UvrSettings(Settings):
    """Where UVR's command line is."""

    cli: Path


class ReaperSettings(Settings):
    """Where REAPER is, and the project that new ones are laid out like.

    Any charting project can be the `template`. Its tracks, plugins and colors are kept, its song is not.
    """

    exe: Path
    template: Path | None = None


class MagmaSettings(Settings):
    """Where Magma's command line is, and Onyx's, which packs what Magma makes."""

    compiler: Path
    onyx: Path


class LibrarySettings(Settings):
    """The folders your own music is in, searched before the web. One on a drive that is not there is skipped."""

    folders: tuple[Path, ...] = ()


class Config(Settings):
    """Everything in the settings file.

    `usual_stems` are those a song is split into when none are named. `models` are in order of
    preference, for stems that several make. `charter` is the name your charts are usually by.
    Only CON files need `magma`.
    """

    usual_stems: tuple[str, ...]
    uvr: UvrSettings
    models: Mapping[str, SeparationModel]
    reaper: ReaperSettings
    magma: MagmaSettings | None = None
    library: LibrarySettings = LibrarySettings()
    charter: str | None = None


def load(path: Path = DEFAULT_FILE) -> Config:
    """Read and validate the settings file."""
    if not path.is_file():
        raise PipelineError(f"{path} not found. Copy {EXAMPLE_FILE} to {path} and edit it.")
    try:
        return Config.model_validate(tomllib.loads(path.read_text(encoding="utf-8")))
    except (tomllib.TOMLDecodeError, ValidationError) as error:
        raise PipelineError(f"{path} is not valid: {error}") from error
