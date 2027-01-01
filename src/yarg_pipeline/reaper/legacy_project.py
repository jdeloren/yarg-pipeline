"""A project made with the REAPER 4 and Rock Band Network setup, brought to REAPER 7."""

from collections.abc import Iterable, Iterator, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import ClassVar

from yarg_pipeline.reaper.files import read_project, write_new_copy
from yarg_pipeline.reaper.project import track_name


@dataclass(frozen=True)
class TrackFiles:
    """A track's text event list and color map, by their names in REAPER's Data folder."""

    text_events: str
    color_map: str | None = None


class LegacyProject:
    """An old project, which can be saved as a copy that REAPER 7 opens cleanly."""

    # 32-bit plugins REAPER 7 cannot load.
    _DEAD_PLUGINS = ("rbprev_vst", "W1 Limiter")
    # The lines REAPER writes after a plugin's block.
    _PLUGIN_WINDOW_SETTINGS = ("FLOATPOS ", "FXID ", "WAK ")
    _GRYBO = "colormap_grybo.png"
    _VOCALS = TrackFiles("Vocals.txt", "rockband_vox-other.png")
    _TRACK_FILES: ClassVar[Mapping[str, TrackFiles]] = {
        "PART DRUMS": TrackFiles("Pro Drums.txt", "colormap_drums.png"),
        "PART BASS": TrackFiles("5-Fret Bass.txt", _GRYBO),
        "PART GUITAR": TrackFiles("5-Fret Guitar.txt", _GRYBO),
        "PART KEYS": TrackFiles("5-Lane Keys.txt", _GRYBO),
        "PART VOCALS": _VOCALS,
        "HARM1": _VOCALS,
        "HARM2": _VOCALS,
        "HARM3": _VOCALS,
        "EVENTS": TrackFiles("Events.txt"),
        "VENUE": TrackFiles("Venue.txt"),
    }

    def __init__(self, source: Path) -> None:
        """Read an old project."""
        self._source = source
        self._lines = read_project(source).splitlines()

    def save_migrated(self, target: Path) -> None:
        """Write a copy beside the original, without dead plugins, its missing files swapped for current ones."""
        lines = self._with_current_files(self._without_dead_plugins())
        write_new_copy(self._source, target, "\n".join(lines) + "\n")

    def _without_dead_plugins(self) -> list[str]:
        """Drop each dead plugin: its bypass line, its block and its window settings."""
        kept: list[str] = []
        remaining = iter(self._lines)
        for line in remaining:
            if not self._opens_dead_plugin(line):
                kept.append(line)
                continue
            if kept and kept[-1].strip().startswith("BYPASS "):
                kept.pop()
            kept += self._after_plugin(remaining)
        return kept

    def _opens_dead_plugin(self, line: str) -> bool:
        """Return whether a line opens the block of a plugin REAPER 7 cannot load."""
        return line.strip().startswith("<VST ") and any(plugin in line for plugin in self._DEAD_PLUGINS)

    def _after_plugin(self, remaining: Iterator[str]) -> list[str]:
        """Skip the rest of a plugin, returning the first line that is not part of it."""
        for line in remaining:
            if line.strip() == ">":
                break
        for line in remaining:
            if not line.strip().startswith(self._PLUGIN_WINDOW_SETTINGS):
                return [line]
        return []

    def _with_current_files(self, lines: Iterable[str]) -> Iterator[str]:
        """Yield the lines with color maps set per track, and text event lists that exist."""
        files: TrackFiles | None = None
        for line in lines:
            content = line.strip()
            if content.startswith("<TRACK"):
                files = None
            if content.startswith("COLORMAP "):
                continue
            if files and content.startswith("TEXTSTRINGFILE "):
                indent = line[: len(line) - len(line.lstrip())]
                yield f'{indent}TEXTSTRINGFILE "{files.text_events}"'
                continue
            yield line
            if name := track_name(line):
                files = self._TRACK_FILES.get(name)
                if files and files.color_map:
                    yield f'    MIDICOLORMAPFN "{files.color_map}"'
