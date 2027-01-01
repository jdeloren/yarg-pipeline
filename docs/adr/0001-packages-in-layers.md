# ADR-0001: Packages in layers

- **Status:** Accepted
- **Date:** 2026-12-31

## Context

The first version was ten modules side by side. Still to come are a project builder, tempo mapping,
five or more instruments, difficulty reductions, energy phrases and export. Side by side, each would
import whichever others were handy.

## Decision

One package per job, in the layers [CONVENTIONS.md](../CONVENTIONS.md) lists, held by import-linter
in CI. Packages in one layer do not know each other; a workflow joins them.

One distribution, not several: everything is used together and released together.

## Consequences

- An instrument, a separation tool or an output format is added without touching the others.
- `charting` knows a REAPER project only by its tempo map, so charts can later be written straight
  to MIDI.
- Joining two packages always needs a workflow, even a short one.
