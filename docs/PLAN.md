# Plan

    song audio -> stems -> REAPER project -> draft notes -> hand charting -> YARG folder
                  (UVR 6)   (tempo map)      (optional)     (REAPER 7)

## Decisions

- **Plain song folder, not CON.** YARG loads a folder holding `notes.mid`, `song.ini` and
  audio stems. Magma and C3 CON Tools are only needed for a real Rock Band 3 console.
- **Command line, not MCP.** UVR 6 ships `UVR_CLI.exe` and REAPER runs scripts, so nothing
  needs an MCP server yet. One could wrap these commands later.
- **REAPER 7 beside 4.22.** The old install stays until an old project is confirmed working
  in the new one.
- **Drafts, not finished charts.** Generated notes are a starting point for hand editing.

## Replacing the REAPER 4.22 setup

| Now | Replacement |
| --- | --- |
| RBN Preview, 32-bit (`rbprev_vst.dll`) | [Chartchotic](https://github.com/noahbaxter/chartchotic) (VST3), finds `PART ...` tracks by name |
| Color maps under `C:\Users\me\...`, a path that does not exist here | Color maps from [yarg-reaper-template](https://github.com/shadowflower64/yarg-reaper-template) |
| C3 template | `YARG.rpp` from the same template, with RBN Preview swapped out |
| CAT 1.3.0 (Python 2) | Port only the tools still needed, such as difficulty reductions |

Chartchotic's documentation lists no vocal, harmony or pro keys support, so those need
another preview. The YARG wiki lists Encore Vocal Preview and ProKeysPreview.

## Stages

1. **Stems and checks.** Done.
2. **REAPER 7.** Installed. `convert` copies of *Stay*, *Liberi Fatali* and *Airbuster* load with
   all notes and audio. Still to confirm: Chartchotic scrolling in time with playback.
   `convert` also drops the 32-bit W1 Limiter, so set a new limiter before any final render.
3. **Project builder.** Create a REAPER project from the template with stems placed and
   tracks named.
4. **Tempo map.** Detect beats for a first draft; correct by hand.
5. **Draft notes.** Score transcription models against the finished charts before adopting
   any. Drums first. A model that writes pitches still needs a step mapping them to frets.
6. **Difficulty reductions.** Draft Hard, Medium and Easy from Expert.
7. **Export.** Render stems to Ogg, write `song.ini`, assemble the folder and run `check`.

*Airbuster* is the first real target.
