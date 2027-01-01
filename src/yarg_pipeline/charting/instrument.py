"""What every instrument offers, so that one drafter can chart any of them."""

from typing import Protocol, Self

from yarg_pipeline.charting.grid import Grid
from yarg_pipeline.midi import Note
from yarg_pipeline.reaper.tempo_map import TempoMap


class Part(Protocol):
    """What an instrument plays, in order of time."""

    def __len__(self) -> int:
        """Return how many times the instrument is struck."""

    @property
    def end_s(self) -> float:
        """When the part is over."""

    def delayed(self, seconds: float) -> Self:
        """Return the part starting later."""

    def until(self, end_s: float) -> Self:
        """Return the part without anything after a time."""

    def snapped(self, tempo_map: TempoMap, grid: Grid) -> Self:
        """Return the part on a grid, and still playable."""

    def notes(self, tempo_map: TempoMap) -> list[Note]:
        """Return the part as the notes that chart it."""

    def lyrics(self, tempo_map: TempoMap) -> list[tuple[float, str]]:
        """Return the words on the notes, each with its beat."""


class Instrument(Protocol):
    """An instrument in a song, able to hear its own part."""

    @property
    def track(self) -> str:
        """The project track its part is charted on."""

    @property
    def grid(self) -> Grid:
        """The grid its notes snap to."""

    def listen(self) -> Part:
        """Return what it plays, in the song's own time."""
