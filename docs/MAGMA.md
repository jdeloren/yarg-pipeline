# CON files

`song con` makes the one file Rock Band 3 loads a song from, which YARG loads too. How it does that,
and what we learned about the programs it uses, is here.

**CON files are optional, and only for sharing**, such as on RhythmVerse. The song folder that
`song export` makes is the finished song: it has the same chart, plays the same in YARG, and is how
a library of songs is kept. Nothing else in the pipeline needs Magma or Onyx, and nothing makes a
CON file unless asked.

## What it needs

- **Magma: C3 Roks Edition**, for `MagmaCompilerC3.exe`. Version 3.3.5 is known to work.
- **Onyx**, for `onyx.exe`. Version 20240928 is known to work.
- Their places, under `[magma]` in `yarg-pipeline.toml`. `doctor` checks them.
- A song file with a `cover`.

## The steps

| Step | Done by | In the code |
| -- | -- | -- |
| Write the chart, sounds, cover and project Magma takes | us | `MagmaProject`, `MagmaAudio`, `CoverPicture` |
| Check the chart and compile it to an `.rba` file | Magma | `MagmaCompiler` |
| Unpack the `.rba` | Onyx | `Onyx` |
| Fill in the details, and lay the files out under their CON names | us | `SongListing`, `ConMaker` |
| Pack the folder into a CON file | Onyx | `Onyx` |

`workflows/con_maker.py` joins them, in a temporary folder. Compiling takes about a minute, most of
it Magma's own sound encoder.

## If Magma refuses a song

The command prints Magma's reasons and makes nothing. Places are given as `[bar:beat:tick]`.

| Magma's rule | What keeps to it |
| -- | -- |
| Phrases shared by several instruments start and end at exactly the same time | `chart energy` |
| Every phrase and solo has notes in every difficulty | `chart energy` |
| The beat track runs to the last beat before the end | The export carries it on, whatever the project has |
| Sound can be turned down by up to 10 dB, and never up | See below |
| The title, artist, album and charter use western European letters | The command names the letter that does not fit |
| The genre is one of its own | `Genre` picks the closest to the one in the song file, or "other" |

Anything else it remarks on, but allows, is printed after `Magma:`.

## What Magma leaves for us

- **Loudness.** A stem can peak above full scale, and Magma takes only files that would cut that
  off. So each is written 6 dB quieter, in 24 bits, and turned back up in the finished song.
- **Difficulty.** Magma writes the lowest number of each level. YARG starts some levels slightly
  higher, so vocals of 3 showed as 2. `SongListing` uses a number from well inside each level.
- **Rating, name and charter.** Magma's compiler leaves the rating at "none" and the song without a
  name of its own. `SongListing` fills them in, with the same distance between notes played without
  a strum as the song folder has.
- **The cover.** Magma keeps it as a bitmap. The game wants 256 by 256 pixels, DXT1 compressed, with
  smaller copies after it and each pair of bytes swapped.

## About the programs

- Magma's compiler finds its own files only when run from its own folder.
- Onyx finds files only when given their whole path.
- A name inside a CON file has at most 40 letters, and the cover's ends in 14 of its own. That
  leaves 26 for the song's.

## Still fixed

Scroll speed, the style of the lights and cameras, and the tambourine are the same for every song,
in `MagmaProject`. Move one to the song file when a song needs it. Harmonies and keys are not made
yet.
