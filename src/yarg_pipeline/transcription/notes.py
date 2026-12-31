"""Finds the pitched notes in a stem, by running Basic Pitch through uv."""

import subprocess
from pathlib import Path

from pydantic import BaseModel, ConfigDict, TypeAdapter

from yarg_pipeline.errors import PipelineError

_RUNNER = Path(__file__).with_name("basic_pitch_runner.py")


class PlayedNote(BaseModel):
    """One note as it sounds, with its MIDI pitch and its strength from 0 to 1."""

    model_config = ConfigDict(frozen=True)

    start_s: float
    end_s: float
    pitch: int
    strength: float


_NOTES = TypeAdapter(list[PlayedNote])


def transcribe(audio: Path, out: Path) -> list[PlayedNote]:
    """Write a stem's notes to a new JSON file, and return them in time order.

    uv fetches what the runner needs the first time, at the versions in its lock file.
    """
    if not audio.is_file():
        raise PipelineError(f"{audio} not found")
    if out.exists():
        raise PipelineError(f"{out} already exists")
    command = ["uv", "run", "--managed-python", "--locked", "--script", str(_RUNNER)]
    try:
        subprocess.run([*command, str(audio.resolve()), str(out.resolve())], check=True)
    except (OSError, subprocess.CalledProcessError) as error:
        raise PipelineError(f"Basic Pitch could not read the notes: {error}") from error
    return read_notes(out)


def read_notes(path: Path) -> list[PlayedNote]:
    """Return the notes `transcribe` wrote."""
    return _NOTES.validate_json(path.read_bytes())
