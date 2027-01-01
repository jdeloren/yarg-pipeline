# Conventions

How code here is written. How songs are charted is in [CHARTING.md](CHARTING.md). A rule a tool
checks is marked **(checked)**.

## Running things

- **Python 3.13**, pinned in `.python-version` and `pyproject.toml`. uv fetches it.

- **One way in:** `uv run yarg-pipeline <group> <command>`. There are no loose scripts.

- Every check, as CI runs them:

  ```
  uv run ruff check
  uv run ruff format --check
  uv run mdformat --check .
  uv run mypy
  uv run lint-imports
  uv run pytest --cov
  uv run pytest -m runner   # outside tools; downloads them the first time
  ```

- **A tool whose packages would clash with ours** gets a runner: one script that names its packages
  at the top, with a lock file beside it. uv runs it in an environment of its own, so nothing is
  installed by hand, here or in CI. The rest of the code calls it as a program, as it does UVR.

## Layout

A package per job, under `src/yarg_pipeline`. Each may import those below it, never above or beside
it **(checked: import-linter)**.

| Layer | Package | Holds |
| -- | -- | -- |
| 1 | `cli` | Arguments, printing and exit codes, one module per command group. Nothing else |
| 2 | `workflows` | Whole jobs that join the packages below |
| 3 | `charting` | What to play: detection to notes, snapping, profiles |
| 3 | `magma` | CON files: what Magma and Onyx take and make |
| 4 | `audio` | Reading sound: hits and tempo |
| 4 | `separation` | UVR |
| 4 | `transcription` | Which notes a stem plays |
| 4 | `reaper` | `.rpp` projects: tempo map, MIDI, migration |
| 4 | `catalog` | Where a song comes from: your own music, then the web |
| 4 | `yarg` | Song folders |
| 5 | `config`, `midi` | Settings; notes and pitches everyone shares |
| 6 | `errors` | `PipelineError` |

- **Adding a feature:** its logic goes in the package for its job, the steps in a workflow, and a
  thin command in `cli`.
- **Tests mirror the packages** under `tests/`, and make their own sounds and projects.

## Structure

- **One main class per file, and the file is named after it:** `DrumPart` is in `drum_part.py`.
  Small records it takes or returns may sit with it.
- **Behaviour lives with the data it is about.** When a function's first argument is a `Project`,
  and it answers a question about that project, it belongs on the project: `project.song_start_s`,
  not `song_start_s(project)`.
- **No private functions or classes at file level (checked).** A leading underscore means "internal
  to this class", so it goes only on a class's methods, attributes and constants. A helper that fits
  no class is a sign that a class is missing.
- **A plain function is fine** when it is public and keeps no state, such as `find_stems(folder)`.
- **A class's constants are on the class.** One that several classes use stands at the top of the
  file.
- **Order inside a class:** constants, `__init__`, properties, public methods, private methods.
- **A property answers** (`song_start_s`, `stem_tracks`) and **a method acts** (`save_copy`,
  `set_steady_tempo`). One that returns a changed copy is named for the result: `snapped`,
  `delayed`.
- **A dataclass is a value.** Its methods may answer questions about its own data or return a
  changed copy. It never reads or writes files, or runs a job.
- **Anything that does work is a normal class, named for what it does:** `Drafter`.
- **One worker, many kinds of thing to work on.** What differs between instruments lives in the
  instrument, behind the `Instrument` protocol. `Drafter` never asks which one it has, so a new
  instrument is a new class and no change to the drafter.
- **Something made in stages is built:** create the `Drafter`, `add` each instrument, then `save`.
- **Wrap, don't inherit.** `ChartingProject` holds a `Project`; it is not a kind of one.

`workflows/drafter.py`, `charting/instrument.py`, `charting/drums.py`, `charting/drum_part.py` and
`reaper/charting_project.py` are the example to follow.

## Code

- **Ruff** formats and lints at 120 columns; **mypy** is strict **(checked)**.
- **Names say what a thing is.** A setting has no unit in its name: times are in seconds and
  loudness in decibels, and a comment beside it says so where they are not.
- **Every public function has a docstring** saying what it does **(checked)**. A step that needs a
  comment inside a function becomes a named function instead.
- **At most 6 arguments, 4 positional; complexity 12 (checked). Commands may have more options.**
  Values that travel together are a frozen dataclass.
- **Settings read from a file are Pydantic models** that refuse unknown keys.
- **A number you would change for a song, by taste or for its recording, goes in the chart
  profile.** It has a default, a line in `profiles/default.toml` and a docstring saying what it
  does. Only a fact, or how a measurement is made, is a constant.
- **Libraries raise `PipelineError`** with a message a person can act on. Only `cli/main.py` turns
  it into an exit code: 0 done, 1 failed, 2 misused.
- **Nothing goes to the web without asking.** Look in what is already on the PC first, then call
  `allow_web` in the command, with a `--yes` option to answer beforehand.
- **Never change a user's project in place.** Write a new copy beside it.
- **Coverage stays at 90% or more (checked).**

## Documentation

Each fact has one home, and the others link to it.

| Document | Holds |
| -- | -- |
| `README.md` | What this is, how to set it up and every command |
| `docs/MAGMA.md` | How CON files are made, and what Magma and Onyx need |
| `docs/CHARTING.md` | How each instrument is charted, the rules, and what each setting does |
| `profiles/default.toml` | The default of every setting **(checked: it matches the code)** |
| `docs/CONVENTIONS.md` | How the code is written |
| `docs/PLAN.md` | What is still to come. What gets built moves to the guide |
| `docs/adr/` | Why a larger decision was made |

- **A change to how something is charted changes the guide with it.** A new setting goes in the
  guide **(checked)**: in the step that uses it, and in the "If you hear this" table if a listener
  would notice it.
- **A new instrument gets a section with the same parts:** what we chart, how it is heard, and if
  you hear this.
- **The guide says what is not done yet**, so a gap is not taken for a mistake.

Larger decisions are recorded in [adr/](adr/).
