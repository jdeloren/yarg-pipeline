# yarg-pipeline

Turn a song into a playable [YARG](https://yarg.in) chart: split it into stems with Ultimate Vocal
Remover 6, chart it in REAPER 7, and build a YARG song folder.

**Status:** early. Stem splitting, old project migration, song checking and Expert drafts of drums,
guitar, bass and vocals work, as do easier difficulties for all but vocals. The rest is in
[docs/PLAN.md](docs/PLAN.md).

## Setup

Needs Windows, [uv](https://docs.astral.sh/uv/), UVR 6 and REAPER 7. uv fetches the right Python.

```powershell
uv sync
Copy-Item yarg-pipeline.example.toml yarg-pipeline.toml   # then edit the paths
uv run yarg-pipeline doctor
```

`project migrate` expects color maps and text event lists in `%APPDATA%\REAPER\Data`: the
`color_maps` and `text_strings` folders from
[yarg-reaper-template](https://github.com/shadowflower64/yarg-reaper-template), plus
`rockband_vox-other.png` from the RBN installer for vocals.

## Commands

Run each as `uv run yarg-pipeline <command>`; add `--help` for its options.

| Command | What it does |
| -- | -- |
| `doctor` | Checks that UVR, the separation models and REAPER are installed |
| `audio split <song> <new folder> [--stems bass,guitar]` | Splits a song into the stems named, or the usual ones |
| `audio split <drum stem> <new folder> --from drums` | Splits a drum stem into kick, snare, toms, hi-hat, ride and crash |
| `audio install-model <.ckpt> <.yaml> <models folder>` | Adds a downloaded separation model to a folder UVR can use |
| `audio notes <stem> <new .json>` | Lists the notes in a stem of one pitched instrument, with [Basic Pitch](https://github.com/spotify/basic-pitch) |
| `project new <new .rpp> <stems folder>` | Starts a song: finds its steady tempo and where its bars start, and lays its stems out in an empty project. `--bpm` and `--first-bar` correct what it found wrong |
| `project migrate <old .rpp>` | Makes a `(Reaper 7)` copy of a REAPER 4 project without its dead plugins and paths |
| `project outline <project> <new> <profile>` | Writes the song's sections and its end, from its profile, into a copy |
| `project retime <project> <new> <stems folder> --bpm 92` | Puts a hand-made chart on the song's own steady beat, in a copy |
| `chart drums <project> <new project> --stem <drum stem> --kit <kit folder>` | Drafts Expert pro drums into a copy of a project |
| `audio lead <guitar stem> <new .wav>` | Takes the lead guitar out of a guitar stem, for `audio notes` and then `chart guitar --lead` |
| `chart guitar <project> <new project> --stem <guitar stem> --notes <.json>` | Drafts Expert guitar into a copy of a project, on the beats it has. `--rival <stem>` removes another instrument's leaking notes; `--light-strums two_notes` thins light strums throughout; `--section <name>` charts only that section again |
| `lyrics find <artist> <title> <stem> <new .lrc>` | Looks a song's words up on [LRCLIB](https://lrclib.net), into a file you can correct. Asks first, unless `--yes` or `-y` |
| `lyrics time <vocal stem> <.lrc or .txt> <new .json>` | Splits the words into syllables, finds when each is sung, and lists the lines it is unsure of |
| `chart vocals <project> <new project> --stem <vocal stem> --words <.json>` | Drafts lead vocals into a copy of a project, a note for each syllable |
| `chart bass <project> <new project> --stem <bass stem>` | Drafts Expert bass into a copy of a project, as single notes |
| `chart easier <project> <new project> --part "PART GUITAR"` | Makes Hard, Medium and Easy from a part's Expert notes; `--kept steady` or `rhythm` sets the feel |
| `chart easier-drums <project> <new project>` | The same for drums; `--driven-by cymbals` or `kick` sets which stays longest |
| `chart energy <project> <new project>` | Places energy, solos and drum fills for the whole song, and lists them; `--flow scarce`, `balanced` or `generous` sets how often |
| `project add-stem <project> <new project> <stem> <name>` | Adds a stem to a copy of a project, on a muted track |
| `project use-stems <project> <new project> <stems folder>` | Plays newly split stems in a copy of a project, in place of its old ones |
| `song details <artist> <title> <new .toml>` | Starts a song file with the album it first came out on and its cover. Looks in your own music, then asks before looking online; `--yes` or `-y` skips the question |
| `song export <project> <songs folder> --stems <folder> --details <.toml> --profile <file>` | Makes the song folder the game loads, and checks it; `--replace` writes over the one there |
| `song con <project> <folder> --stems <folder> --details <.toml> --profile <file>` | Optional, for sharing: makes a Rock Band CON file with Magma, which YARG loads too; `--replace` writes over the one there |
| `song check <song folder>` | Finds missing difficulties, details and audio, or a chart longer than the song |

Choose the separation models in `yarg-pipeline.toml`, and which stems each makes; any model UVR 6
can run works. A new kind of stem needs a model and its settings, not new code.

`chart drums --bpm 164` refines a rough tempo against the whole song, rebuilds the tempo map and
snaps notes to the grid. It refuses if the song does not hold one tempo. Without `--bpm` the
project's tempo map is kept. Notes then snap if it has one steady tempo, and otherwise go at the
exact time of each hit.

`--profile <file>` charts a song differently from the default. A profile names only what it changes.
**[docs/CHARTING.md](docs/CHARTING.md) explains how each instrument is charted and what to change
when a draft is not right.**

`project new` lays a song out like the `template` under `[reaper]` in `yarg-pipeline.toml`, keeping
its tracks, plugins and colors. Any charting project will do, as its song is left out. Check that
the count-in and the bar lines fit the music before charting, as everything after depends on them.

To split a word differently, put hyphens in it in the lyrics file, such as `fi-re`, and run
`lyrics time` again. Words in brackets are left out, as they are usually backing vocals.

## From project to game

1. `song details` starts a **song file**: title, artist, the original album, year, genre, track,
   charter, cover, a rating such as `"family friendly"`, and how hard each part is from 0 to 6. What
   it could not find is left as a comment. Fill those in.
2. `song export` makes the folder. Put it where the game looks for songs.
3. That folder is the finished song. Only to share it with Rock Band players, `song con` makes a
   single CON file from the same song file. It needs a cover, Magma and Onyx;
   [docs/MAGMA.md](docs/MAGMA.md) explains how, and what to do if Magma refuses a song. Use one or
   the other, as the game lists a song twice if it finds both.

The game never makes a part louder for whoever plays it. It only cuts the part's sound when they
miss. If an instrument is faint in the recording, turn it up under `[volume]` in the song file, such
as `bass = 8`. That is in decibels, and 6 is twice as strong.

Your own music is always searched first, in the `folders` of `[library]` in `yarg-pipeline.toml`. A
drive that is not plugged in is named and skipped. Compilations do not count as the original album.
Online, only the artist and title are sent, to MusicBrainz and the Cover Art Archive. Set `charter`
in the same file to have your name filled in.

The export has a file for each instrument, and one with everything else and the count-in. All start
and end with the chart. Songs are taken to be in 4/4.

## Development

How the code is written and checked is in [docs/CONVENTIONS.md](docs/CONVENTIONS.md).

Audio, stems, lyrics, model weights and `*_rb3con` files are git-ignored. Keep it that way: the
songs are copyrighted.

## License

Copyright (C) 2026 jdeloren. Free software under the [GNU General Public License v3.0](LICENSE): use
it, change it and share it, and share any changed version under the same license. It comes with no
warranty.

The license covers this code only. Songs, UVR, REAPER and separation models each have their own
terms.
