# yarg-pipeline

Turn a song into a playable [YARG](https://yarg.in) chart: split it into stems with
Ultimate Vocal Remover 6, chart it in REAPER 7, and build a YARG song folder.

**Status:** early. Stem splitting, chart checking and old project conversion work. The REAPER and note-drafting
stages are planned in [docs/PLAN.md](docs/PLAN.md).

## Setup

Needs Windows, [uv](https://docs.astral.sh/uv/) and UVR 6.

```powershell
uv sync
Copy-Item yarg-pipeline.example.toml yarg-pipeline.toml   # then edit the paths
uv run yarg-pipeline doctor
```

`convert` expects color maps and text event lists in `%APPDATA%\REAPER\Data`: the `color_maps`
and `text_strings` folders from [yarg-reaper-template](https://github.com/shadowflower64/yarg-reaper-template),
plus `rockband_vox-other.png` from the RBN installer for vocals.

## Commands

| Command | What it does |
| --- | --- |
| `doctor` | Checks that UVR, the separation model and REAPER are installed |
| `stems <audio> <new folder>` | Splits a song into `drums.wav`, `bass.wav`, `guitar.wav` and so on |
| `convert <old .rpp>` | Makes a `(Reaper 7)` copy of a REAPER 4 project without its dead plugins and paths |
| `check <song folder>` | Finds missing difficulties, metadata and audio, or a chart longer than the song |

Run tests with `uv run pytest`.

Audio, stems, model weights and `*_rb3con` files are git-ignored. Keep it that way:
the songs are copyrighted.
