# Plan

```
song audio -> stems -> REAPER project -> draft notes -> hand charting -> YARG folder
              (UVR 6)   (tempo map)      (optional)     (REAPER 7)
```

## Decisions

- **Plain song folder, not CON.** YARG loads a folder holding `notes.mid`, `song.ini` and audio
  stems. Magma and C3 CON Tools are only needed for a real Rock Band 3 console.
- **Command line, not MCP.** UVR 6 ships `UVR_CLI.exe` and REAPER runs scripts, so nothing needs an
  MCP server yet. One could wrap these commands later.
- **REAPER 7 beside 4.22.** The old install stays until an old project is confirmed working in the
  new one.
- **uv, not Docker.** REAPER and UVR are Windows apps, and UVR reaches the AMD card through
  DirectML, so a container would lose the GPU and still need both apps outside it.
- **Tempo from the drum stem, after splitting.** Drums carry the beat with less clutter.
- **Drafts, not finished charts.** Generated notes are a starting point for hand editing.

## Replacing the REAPER 4.22 setup

| Now | Replacement |
| -- | -- |
| RBN Preview, 32-bit (`rbprev_vst.dll`) | [Chartchotic](https://github.com/noahbaxter/chartchotic) (VST3), finds `PART ...` tracks by name |
| Color maps under `C:\Users\me\...`, a path that does not exist here | Color maps from [yarg-reaper-template](https://github.com/shadowflower64/yarg-reaper-template) |
| C3 template | `YARG.rpp` from the same template, with RBN Preview swapped out |
| CAT 1.3.0 (Python 2) | Port only the tools still needed, such as difficulty reductions |

Chartchotic's documentation lists no vocal, harmony or pro keys support, so those need another
preview. The YARG wiki lists Encore Vocal Preview and ProKeysPreview.

## Stages

1. **Stems and checks.** Done.
2. **REAPER 7.** Installed. `project migrate` copies of *Stay*, *Liberi Fatali* and *Airbuster* load
   with all notes and audio. Still to confirm: Chartchotic scrolling in time with playback.
   `project migrate` also drops the 32-bit W1 Limiter, so set a new limiter before any final render.
3. **Project builder.** Create a REAPER project from the template with stems placed and tracks
   named.
4. **Tempo map.** A steady tempo can be refined from a rough guess. Still to do: finding it unaided,
   and mapping songs that drift, such as *Stay*.
5. **Draft notes.** Expert drums work through `audio split --from drums` and `chart drums`. Scored
   against the hand-made *Stay* chart (50 ms tolerance, after removing a constant 120 ms offset)
   F-scores are kick 0.73, snare 0.67, yellow 0.51, blue 0.11, green 0.07, so cymbal and tom lanes
   need work. Bass and guitar come next and need a step mapping pitches to frets.
6. **Difficulty reductions.** Hard, Medium and Easy from Expert, by rules per instrument, with how
   much to thin set by the profile. Comes before energy phrases. See below.
7. **Energy phrases.** See below.
8. **Export.** Render stems to Ogg, write `song.ini`, assemble the folder and run `song check`.

*Airbuster* is the first real target.

## When an instrument's chart is complete

Drums are the first instrument, and are not complete until they have:

- Expert notes good enough to need only light editing.
- Hard, Medium and Easy.
- **Energy phrases, a mix of shared and solo.** A shared phrase covers the same span on two or more
  instruments, so the band can play it in unison. A solo phrase is on one instrument alone.

Shared phrases cannot be settled from the drums alone. So phrases will be planned **for the song,
not per instrument**: one plan, made from its sections, says where each phrase falls and which
instruments share it. Drums can take theirs from the plan now, and each later instrument takes its
own from the same plan. A phrase shared with an instrument that turns out to be resting there must
move or become solo, so the plan is checked again as each instrument is added.

## Guitar

Next after drums. Decided so far:

- **Guitar is the feature throughout, for now.** Strings are not charted anywhere yet.
- **Later, a switch for the featured instrument.** In some sections another instrument, such as the
  strings, leads the mix and the guitar part should follow it. Off by default; set per section.
- **Chords mirror what is played.** On acoustic guitar the charted shape follows the chord being
  fretted. Power chords on electric should do the same. Where that is a pain to play, keep the
  chords and every strum, and move the hand less: do not drop to single notes. How pitches and
  chords become lanes will change as it is tried, so the mapping is a profile choice.
- **Feel belongs to the whole song, not a section.** Where a recording can be charted more than one
  way, the choice is a setting for the song. Draft each and play them. The first is `light_strums`.

## Difficulty reductions

For guitar, decided so far:

- **Easy** uses green, red and yellow only. **Medium** adds blue, never orange. **Hard** uses all
  five.
- **Hard** keeps most notes. Steady rhythmic runs stay, as they are easy to play. It may gloss over
  hammer-ons, pull-offs and other details, and simplify chord changes that are hard to reach.
- **Which notes Medium and Easy drop** is a matter of feel, still to be worked out and tried.

Energy phrases come after this, as they have to sit on notes that every difficulty keeps.

## Charting profiles

Every choice of taste comes from a profile ([ADR-0002](adr/0002-chart-profiles.md)). Built so far
for drums: sensitivity per kit piece, cymbal lanes and the grid. To come with their features: how
hard each difficulty thins, and how many phrases there are and what share are in unison.
