# yarg-pipeline

Turn a song into a playable [YARG](https://yarg.in) chart: split it into stems with
Ultimate Vocal Remover 6, chart it in REAPER 7, and build a YARG song folder.

**Status:** early. Stem splitting and chart checking work. The REAPER and note-drafting
stages are planned in [docs/PLAN.md](docs/PLAN.md).

## Setup

Needs Windows, [uv](https://docs.astral.sh/uv/) and UVR 6.

```powershell
uv sync
Copy-Item yarg-pipeline.example.toml yarg-pipeline.toml   # then edit the paths
uv run yarg-pipeline doctor
```

## Commands

| Command | What it does |
| --- | --- |
| `doctor` | Checks that UVR, the separation model and REAPER are installed |
| `stems <audio> <new folder>` | Splits a song into `drums.wav`, `bass.wav`, `guitar.wav` and so on |
| `check <song folder>` | Finds missing difficulties, metadata and audio, or a chart longer than the song |

Run tests with `uv run pytest`.

Audio, stems, model weights and `*_rb3con` files are git-ignored. Keep it that way:
the songs are copyrighted.
