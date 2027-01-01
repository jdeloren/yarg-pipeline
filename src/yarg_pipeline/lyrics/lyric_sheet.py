"""The words of a song, line by line."""

import re
from dataclasses import dataclass, replace
from pathlib import Path
from typing import ClassVar

from yarg_pipeline.errors import PipelineError


@dataclass(frozen=True)
class LyricLine:
    """One sung line, and when it starts if that is known."""

    words: tuple[str, ...]
    start_s: float | None = None


@dataclass(frozen=True)
class LyricSheet:
    """A song's lines in the order they are sung. Words in brackets, sung behind the lead, are left out."""

    lines: tuple[LyricLine, ...]

    _TIMED: ClassVar[re.Pattern[str]] = re.compile(r"\[(\d+):(\d+(?:\.\d+)?)\]")
    _TAG: ClassVar[re.Pattern[str]] = re.compile(r"\[[^\]]*\]")
    _BEHIND: ClassVar[re.Pattern[str]] = re.compile(r"\([^)]*\)")
    _LETTER: ClassVar[re.Pattern[str]] = re.compile(r"[^\W\d_]")
    _UNWANTED: ClassVar[re.Pattern[str]] = re.compile(r"[^\w'?!-]")

    @classmethod
    def parse(cls, text: str) -> "LyricSheet":
        """Read plain lines, or the timed lines of an .lrc file."""
        lines = [cls._line(line) for line in text.replace("’", "'").splitlines()]  # noqa: RUF001
        return cls(tuple(line for line in lines if line.words))

    @classmethod
    def read(cls, path: Path) -> "LyricSheet":
        """Read a lyric file."""
        try:
            sheet = cls.parse(path.read_text(encoding="utf-8-sig"))
        except (OSError, UnicodeDecodeError) as error:
            raise PipelineError(f"{path} is not a readable lyric file: {error}") from error
        if not sheet.lines:
            raise PipelineError(f"{path} has no words")
        return sheet

    @property
    def is_timed(self) -> bool:
        """Whether every line says when it starts, in order."""
        starts = [line.start_s for line in self.lines if line.start_s is not None]
        return len(starts) == len(self.lines) and starts == sorted(starts)

    def untimed(self) -> "LyricSheet":
        """Return the words alone, for a recording the times do not fit."""
        return LyricSheet(tuple(replace(line, start_s=None) for line in self.lines))

    @classmethod
    def _line(cls, line: str) -> LyricLine:
        """Read one line."""
        timed = cls._TIMED.match(line.strip())
        start_s = int(timed[1]) * 60 + float(timed[2]) if timed else None
        sung = cls._BEHIND.sub(" ", cls._TAG.sub(" ", line))
        words = (cls._UNWANTED.sub("", word).strip("-") for word in sung.split())
        return LyricLine(tuple(word for word in words if cls._LETTER.search(word)), start_s)
