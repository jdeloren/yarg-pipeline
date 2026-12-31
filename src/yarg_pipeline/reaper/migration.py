"""Brings projects made with the REAPER 4 and Rock Band Network setup to REAPER 7."""

from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from pathlib import Path

from yarg_pipeline.reaper.files import read_project, write_new_copy
from yarg_pipeline.reaper.project import track_name

# 32-bit plugins REAPER 7 cannot load.
_DEAD_PLUGINS = ("rbprev_vst", "W1 Limiter")
# The lines REAPER writes after a plugin's block.
_PLUGIN_WINDOW_SETTINGS = ("FLOATPOS ", "FXID ", "WAK ")
_GRYBO = "colormap_grybo.png"
_VOCALS = "rockband_vox-other.png"


@dataclass(frozen=True)
class _TrackFiles:
    """A track's text event list and color map, by their names in REAPER's Data folder."""

    text_events: str
    color_map: str | None = None


_TRACK_FILES = {
    "PART DRUMS": _TrackFiles("Pro Drums.txt", "colormap_drums.png"),
    "PART BASS": _TrackFiles("5-Fret Bass.txt", _GRYBO),
    "PART GUITAR": _TrackFiles("5-Fret Guitar.txt", _GRYBO),
    "PART KEYS": _TrackFiles("5-Lane Keys.txt", _GRYBO),
    "PART VOCALS": _TrackFiles("Vocals.txt", _VOCALS),
    "HARM1": _TrackFiles("Vocals.txt", _VOCALS),
    "HARM2": _TrackFiles("Vocals.txt", _VOCALS),
    "HARM3": _TrackFiles("Vocals.txt", _VOCALS),
    "EVENTS": _TrackFiles("Events.txt"),
    "VENUE": _TrackFiles("Venue.txt"),
}


def migrate_file(source: Path, target: Path) -> None:
    """Write a REAPER 7 copy of an old project beside it."""
    write_new_copy(source, target, migrate(read_project(source)))


def migrate(text: str) -> str:
    """Return a project without its dead plugins, its missing files swapped for current ones."""
    lines = _with_current_files(_without_dead_plugins(text.splitlines()))
    return "\n".join(lines) + "\n"


def _without_dead_plugins(lines: Iterable[str]) -> list[str]:
    """Drop each dead plugin: its bypass line, its block and its window settings."""
    kept: list[str] = []
    remaining = iter(lines)
    for line in remaining:
        if not _opens_dead_plugin(line):
            kept.append(line)
            continue
        if kept and kept[-1].strip().startswith("BYPASS "):
            kept.pop()
        kept += _after_plugin(remaining)
    return kept


def _opens_dead_plugin(line: str) -> bool:
    """Return whether a line opens the block of a plugin REAPER 7 cannot load."""
    return line.strip().startswith("<VST ") and any(plugin in line for plugin in _DEAD_PLUGINS)


def _after_plugin(remaining: Iterator[str]) -> list[str]:
    """Skip the rest of a plugin, returning the first line that is not part of it."""
    for line in remaining:
        if line.strip() == ">":
            break
    for line in remaining:
        if not line.strip().startswith(_PLUGIN_WINDOW_SETTINGS):
            return [line]
    return []


def _with_current_files(lines: Iterable[str]) -> Iterator[str]:
    """Yield the lines with color maps set per track, and text event lists that exist."""
    files: _TrackFiles | None = None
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
            files = _TRACK_FILES.get(name)
            if files and files.color_map:
                yield f'    MIDICOLORMAPFN "{files.color_map}"'
