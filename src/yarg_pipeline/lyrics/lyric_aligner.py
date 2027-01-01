"""Finds when each syllable is sung, by running a speech model through uv."""

import json
import subprocess
from collections.abc import Sequence
from itertools import groupby
from pathlib import Path
from statistics import fmean
from tempfile import TemporaryDirectory

from pydantic import BaseModel, ConfigDict, TypeAdapter

from yarg_pipeline.errors import PipelineError
from yarg_pipeline.lyrics.lyric_sheet import LyricSheet
from yarg_pipeline.lyrics.syllabifier import Syllabifier


class SungSyllable(BaseModel):
    """A syllable, the line it is in, when it is sung and how sure the model is, from 0 to 1."""

    model_config = ConfigDict(frozen=True)

    text: str
    line: int
    start_s: float
    end_s: float
    sureness: float


class LyricAligner:
    """Times the words of a sheet against the vocals that sing them."""

    _RUNNER = Path(__file__).with_name("lyric_aligner_runner.py")
    _SYLLABLES = TypeAdapter(list[SungSyllable])
    _DOUBTFUL = 0.45

    def __init__(self, sheet: LyricSheet) -> None:
        """Take the words to time. If their lines have times, none strays far from its own."""
        self._sheet = sheet
        self._syllabifier = Syllabifier()

    def align(self, vocals: Path, out: Path) -> list[SungSyllable]:
        """Write when each syllable is sung to a new JSON file, and return them.

        uv fetches what the runner needs the first time, at the versions in its lock file.
        """
        if not vocals.is_file():
            raise PipelineError(f"{vocals} not found")
        if out.exists():
            raise PipelineError(f"{out} already exists")
        command = ["uv", "run", "--managed-python", "--locked", "--script", str(self._RUNNER)]
        with TemporaryDirectory() as folder:
            lines = Path(folder) / "lines.json"
            lines.write_text(json.dumps(self.lines()), encoding="utf-8")
            try:
                subprocess.run([*command, str(vocals.resolve()), str(lines), str(out.resolve())], check=True)
            except (OSError, subprocess.CalledProcessError) as error:
                raise PipelineError(f"the words could not be timed: {error}") from error
        return self.read(out)

    @classmethod
    def read(cls, path: Path) -> list[SungSyllable]:
        """Return the syllables `align` wrote."""
        try:
            return cls._SYLLABLES.validate_json(path.read_bytes())
        except (OSError, ValueError) as error:
            raise PipelineError(f"{path} is not a list of timed syllables: {error}") from error

    @classmethod
    def doubtful_lines(cls, sung: Sequence[SungSyllable]) -> list[list[SungSyllable]]:
        """Return the lines the model is unsure of as a whole, as a syllable or two in doubt is usual."""
        lines = [list(line) for _, line in groupby(sung, key=lambda syllable: syllable.line)]
        return [line for line in lines if fmean(syllable.sureness for syllable in line) < cls._DOUBTFUL]

    def lines(self) -> list[dict[str, object]]:
        """Return each line's words in syllables, and its time if the sheet has them."""
        return [
            {
                "start_s": line.start_s if self._sheet.is_timed else None,
                "words": [self._syllabifier.split(word) for word in line.words],
            }
            for line in self._sheet.lines
        ]
