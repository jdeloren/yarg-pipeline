"""Machine-specific settings, read from yarg-pipeline.toml."""

import tomllib
from dataclasses import dataclass
from pathlib import Path

DEFAULT_FILE = Path("yarg-pipeline.toml")


@dataclass(frozen=True)
class Config:
    uvr_cli: Path
    uvr_models: Path
    uvr_method: str
    uvr_model: str
    reaper_exe: Path


def load(path: Path = DEFAULT_FILE) -> Config:
    if not path.is_file():
        raise FileNotFoundError(
            f"{path} not found. Copy yarg-pipeline.example.toml to {path} and edit it."
        )
    data = tomllib.loads(path.read_text(encoding="utf-8"))
    try:
        uvr = data["uvr"]
        return Config(
            uvr_cli=Path(uvr["cli"]),
            uvr_models=Path(uvr["models_dir"]),
            uvr_method=uvr["method"],
            uvr_model=uvr["model"],
            reaper_exe=Path(data["reaper"]["exe"]),
        )
    except KeyError as e:
        raise ValueError(f"{path} is missing the setting {e}") from e
