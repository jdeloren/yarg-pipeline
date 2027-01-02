# Plan

```
song audio -> stems -> REAPER project -> draft notes -> hand charting -> YARG folder
              (UVR 6)   (tempo map)      (optional)     (REAPER 7)
```

## Decisions

- **Plain song folder, not CON.** YARG loads a folder holding `notes.mid`, `song.ini` and audio
  stems, and a library of songs is kept as such folders. CON files are optional, for sharing, and
  stay out of the usual run: one command that runs the whole pipeline must leave them off unless
  asked.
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
3. **Project builder.** Done: `project new`, described in the [README](../README.md).
4. **Tempo map.** A steady tempo is found unaided, and so are the bars. Still to do: mapping songs
   that drift, such as *Stay*, and bars that are not in 4/4.
5. **Draft notes.** Expert drums work through `audio split --from drums` and `chart drums`. Scored
   against the hand-made *Stay* chart (50 ms tolerance, after removing a constant 120 ms offset)
   F-scores are kick 0.73, snare 0.67, yellow 0.51, blue 0.11, green 0.07, before tom lanes were
   reworked. Guitar, bass and vocals work too.
6. **Difficulty reductions.** Hard, Medium and Easy from Expert, by rules per instrument, with how
   much to thin set by the profile. See below.
7. **Energy phrases.** Done, with solos and drum fills. Planned for the whole song at once, and
   described in [CHARTING.md](CHARTING.md).
8. **Export.** Done: `song details` and `song export`, described in the [README](../README.md). CON
   files with Magma are done too: `song con`, described in [MAGMA.md](MAGMA.md). Still to do: songs
   that are not in 4/4, harmonies and keys.

*You & Me* is playable from start to finish, but began as a hand-made project. *Samurai Cop* is
next, from nothing but its recording. *Airbuster* follows.

## Checking against a tab

Optional, and off unless asked. A tab or another chart checks what was heard in the stems, for any
instrument. It never places a note: the recording decides.

- **Where from.** A file named on the command line, then a folder of tabs on the PC, in the
  settings. Only then the web, after asking, with `--yes` to answer beforehand, as `song details`
  does.
- **Sites that refuse programs are not read by one.** For those, the command opens the page for the
  user to save.
- **What kinds.** Guitar Pro files, MIDI, other song folders, and tab pages saved from a browser.
- **What it says.** It lines the tab up with the song's beats, then lists by bar and time where the
  two disagree, and how sure the stem is there. A tab can be of another version of the song, or
  wrong, so it says how well the whole of it matches first.

## Keeping finished charts as they are

A later feature. A change made for one song must not alter the charts of songs that are already
good, so a command redrafts those and says what moved.

- **The songs stay out of the repo.** Their stems, heard notes, profiles and approved projects sit
  in a folder named in the settings. Without that folder the check is skipped, as on GitHub.
- **What it compares.** Each instrument is drafted again from the same stems with the same profile,
  then compared note by note with the approved chart. Hand edits are kept apart from drafts, so that
  an edit does not count as a change.
- **What it says.** Nothing moved, or a list by song, instrument and time of what was added and
  lost. A change that is wanted is approved, and becomes what later runs compare with.
- **Models too.** The same comparison tells what a new separation model would do to a finished song.

## When an instrument's chart is complete

Drums are the first instrument, and are not complete until they have:

- Expert notes good enough to need only light editing.
- Hard, Medium and Easy.
- Energy phrases, a mix of band-wide and its own, and drum fills.

## Guitar

Built, and described in [CHARTING.md](CHARTING.md). Still to come:

- **Following another instrument.** A lead guitar can take over for a while. Strings or another stem
  cannot yet.

## Difficulty reductions

Built for guitar, bass and drums, and described in [CHARTING.md](CHARTING.md).

## Charting profiles

Every choice of taste comes from a profile ([ADR-0002](adr/0002-chart-profiles.md)), and every
setting is explained in [CHARTING.md](CHARTING.md).
