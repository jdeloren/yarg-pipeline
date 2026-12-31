"""Make a REAPER 7 copy of a project built with the old REAPER 4 / RBN setup."""

import re
from pathlib import Path

# 32-bit plugins REAPER 7 cannot load
DEAD_PLUGINS = ("rbprev_vst", "W1 Limiter")

_GRYBO = "colormap_grybo.png"
_VOX = "rockband_vox-other.png"
# track name: (color map, text event list), both under REAPER's Data folder
TRACK_FILES = {
    "PART DRUMS": ("colormap_drums.png", "Pro Drums.txt"),
    "PART BASS": (_GRYBO, "5-Fret Bass.txt"),
    "PART GUITAR": (_GRYBO, "5-Fret Guitar.txt"),
    "PART KEYS": (_GRYBO, "5-Lane Keys.txt"),
    "PART VOCALS": (_VOX, "Vocals.txt"),
    "HARM1": (_VOX, "Vocals.txt"),
    "HARM2": (_VOX, "Vocals.txt"),
    "HARM3": (_VOX, "Vocals.txt"),
    "EVENTS": (None, "Events.txt"),
    "VENUE": (None, "Venue.txt"),
}
_TRACK_NAME = re.compile(r'^    NAME (?:"([^"]*)"|(\S+))$')


def convert(text: str) -> str:
    out: list[str] = []
    lines = text.splitlines()
    track = None
    i = 0
    while i < len(lines):
        line = lines[i]
        word = line.strip()
        if word.startswith("<TRACK"):
            track = None
        if word.startswith("<VST ") and any(p in word for p in DEAD_PLUGINS):
            # A plugin is a BYPASS line, its <VST ...> block, then its window settings.
            if out and out[-1].strip().startswith("BYPASS "):
                out.pop()
            while lines[i].strip() != ">":
                i += 1
            i += 1
            while lines[i].strip().split(" ")[0] in ("FLOATPOS", "FXID", "WAK"):
                i += 1
            continue
        if word.startswith("COLORMAP "):
            i += 1
            continue  # replaced by the track-level color map below
        if word.startswith("TEXTSTRINGFILE ") and track in TRACK_FILES:
            indent = line[: len(line) - len(line.lstrip())]
            line = f'{indent}TEXTSTRINGFILE "{TRACK_FILES[track][1]}"'
        out.append(line)
        if m := _TRACK_NAME.match(line):
            track = m[1] if m[1] is not None else m[2]
            color_map = TRACK_FILES.get(track, (None, None))[0]
            if color_map:
                out.append(f'    MIDICOLORMAPFN "{color_map}"')
        i += 1
    return "\n".join(out) + "\n"


def convert_file(source: Path, target: Path) -> None:
    if target.exists():
        raise FileExistsError(f"{target} already exists")
    if source.resolve().parent != target.resolve().parent:
        raise ValueError("keep the copy beside the original so relative audio paths still work")
    text = source.read_text(encoding="utf-8", errors="surrogateescape")
    with target.open("w", encoding="utf-8", errors="surrogateescape", newline="\r\n") as f:
        f.write(convert(text))
