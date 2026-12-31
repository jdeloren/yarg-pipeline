# Conventions

How code here is written. A rule a tool checks is marked **(checked)**.

## Running things

- **Python 3.13**, pinned in `.python-version` and `pyproject.toml`. uv fetches it.
- **One way in:** `uv run yarg-pipeline <group> <command>`. There are no loose scripts.
- Every check, as CI runs them:

      uv run ruff check
      uv run ruff format --check
      uv run mypy
      uv run lint-imports
      uv run pytest --cov
      uv run pytest -m runner   # outside tools; downloads them the first time

- **A tool that needs another Python** gets a runner: one script that names its Python and packages at
  the top, with a lock file beside it. uv runs it in an environment of its own, so nothing is
  installed by hand, here or in CI. The rest of the code calls it as a program, as it does UVR.

## Layout

A package per job, under `src/yarg_pipeline`. Each may import those below it, never above or
beside it **(checked: import-linter)**.

| Layer | Package | Holds |
| --- | --- | --- |
| 1 | `cli` | Arguments, printing and exit codes, one module per command group. Nothing else |
| 2 | `workflows` | Whole jobs that join the packages below |
| 3 | `charting` | What to play: detection to notes, snapping, profiles |
| 4 | `audio` | Reading sound: hits and tempo |
| 4 | `separation` | UVR |
| 4 | `transcription` | Which notes a stem plays |
| 4 | `reaper` | `.rpp` projects: tempo map, MIDI, migration |
| 4 | `yarg` | Song folders |
| 5 | `config`, `midi` | Settings; notes and pitches everyone shares |
| 6 | `errors` | `PipelineError` |

- **Adding a feature:** its logic goes in the package for its job, the steps in a workflow, and
  a thin command in `cli`.
- **Tests mirror the packages** under `tests/`, and make their own sounds and projects.

## Code

- **Ruff** formats and lints at 120 columns; **mypy** is strict **(checked)**.
- **Names say what a thing is**, with units where a number has one: `min_gap_s`, `length_beats`.
- **Every public function has a docstring** saying what it does **(checked)**. A step that needs
  a comment inside a function becomes a named function instead.
- **At most 6 arguments, 4 positional; complexity 12 (checked).** Values that travel together are
  a frozen dataclass.
- **Settings read from a file are Pydantic models** that refuse unknown keys.
- **Constants** stand at the top of their module. A number that is taste goes in the chart
  profile; one that is fact stays a constant.
- **Libraries raise `PipelineError`** with a message a person can act on. Only `cli/main.py`
  turns it into an exit code: 0 done, 1 failed, 2 misused.
- **Never change a user's project in place.** Write a new copy beside it.
- **Coverage stays at 90% or more (checked).**

Larger decisions are recorded in [adr/](adr/).
