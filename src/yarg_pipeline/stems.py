"""Split a song into stems with UVR 6's headless command line."""

import re
import subprocess
from pathlib import Path

from .config import Config, Model

# UVR names its files "1_<song>_(Drums).wav"
_STEM = re.compile(r"_\((?P<stem>[^()]+)\)$")


def command(cli: Path, model: Model, audio: Path, out: Path) -> list[str]:
    return [
        str(cli),
        "--models-dir", str(model.models_dir),
        "separate",
        "--method", model.method,
        "--model", model.name,
        "--defaults",
        "--format", "WAV",
        # Separated stems can peak above full scale; float keeps them unclipped.
        "--set", "wav_type_set=32-bit Float",
        "--output", str(out),
        str(audio),
    ]


def stem_name(path: Path) -> str | None:
    m = _STEM.search(path.stem)
    return m["stem"].lower() if m else None


def separate(cfg: Config, model: Model, audio: Path, out: Path) -> dict[str, Path]:
    """Write <out>/<stem>.wav for each stem and return them by name."""
    if not audio.is_file():
        raise FileNotFoundError(audio)
    if out.exists() and any(out.iterdir()):
        raise FileExistsError(f"{out} is not empty; choose a new folder")
    out.mkdir(parents=True, exist_ok=True)
    subprocess.run(command(cfg.uvr_cli, model, audio.resolve(), out.resolve()), check=True)

    stems = {}
    for f in sorted(out.glob("*.wav")):
        if name := stem_name(f):
            stems[name] = f.rename(out / f"{name}.wav")
    if not stems:
        raise RuntimeError(f"UVR finished but wrote no stems to {out}")
    return stems
