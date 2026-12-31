# ADR-0002: Charting choices live in profiles

- **Status:** Accepted
- **Date:** 2026-12-31

## Context

Most songs will be charted the same way, but some should be charted differently: denser,
simpler, or with cymbals in other lanes. As constants, those choices could change only by
changing code for every song.

## Decision

A `ChartProfile` holds every charting choice that is taste. Its defaults are the default
profile. A TOML file overrides only what it names, and a misspelled key is an error. Each
instrument has its own section.

Difficulty reductions and energy phrases will take their choices from the same profile.

## Consequences

- A song's profile can be kept beside it and its draft made again.
- A new charting rule must decide whether its numbers are taste or fact.
