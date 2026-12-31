"""Machine-specific settings, read from yarg-pipeline.toml."""

import tomllib
from dataclasses import dataclass
from pathlib import Path

DEFAULT_FILE = Path("yarg-pipeline.toml")


@dataclass(frozen=True)
class Model:
    models_dir: Path
    method: str
    name: str


@dataclass(frozen=True)
class Config:
    uvr_cli: Path
    stems: Model
    kit: Model
    reaper_exe: Path


def load(path: Path = DEFAULT_FILE) -> Config:
    if not path.is_file():
        raise FileNotFoundError(
            f"{path} not found. Copy yarg-pipeline.example.toml to {path} and edit it."
        )
    data = tomllib.loads(path.read_text(encoding="utf-8"))

    def model(name: str) -> Model:
        m = data["models"][name]
        return Model(Path(m["models_dir"]), m["method"], m["model"])

    try:
        return Config(
            uvr_cli=Path(data["uvr"]["cli"]),
            stems=model("stems"),
            kit=model("kit"),
            reaper_exe=Path(data["reaper"]["exe"]),
        )
    except KeyError as e:
        raise ValueError(f"{path} is missing the setting {e}") from e
