# Charting guide

How each instrument is turned into notes, the rules we follow, and what to change when a draft is
not right.

- To fix a draft that is wrong, go to the instrument and find its **If you hear this** table.
- Every setting is named here. Its default is in [profiles/default.toml](../profiles/default.toml).
- How the code is written is in [CONVENTIONS.md](CONVENTIONS.md). What is still to come is in
  [PLAN.md](PLAN.md).

## How to change a draft

A song's choices live in its **profile**, a small text file kept beside its REAPER project. It names
only what that song does differently:

```toml
[drums]
tom_lanes = ["green", "blue"]   # yellow is for the cymbals

[drums.sensitivity]
ride = 0.7
```

1. Change one setting in the profile.
2. Run the instrument's `chart` command again with `--profile <file>`. It writes a new project and
   leaves the old one alone.
3. Play both, and keep the better one.

**A redraft replaces every note on that instrument's track**, in all four difficulties, including
notes placed by hand. Other tracks are not touched. So settle the settings first, edit by hand
after, then run `chart easier`, and [`chart energy`](#energy-solos-and-drum-fills) last. A redraft
of a whole part also removes its energy.

## Rules for every instrument

- **The recording decides.** Notes come from the stem, and timing from the recording. A tab or
  another chart is used to check a draft, never to place a note.
- **What sounds alike is charted alike.** A player should not hear a hit that is missing next to an
  equal one that is not.
- **Feel belongs to the whole song.** Where a part can fairly be charted two ways, the choice is one
  setting for the song. Draft both and play them.
- **A draft stays playable.** Each instrument has a limit on how fast or how many notes come at
  once, and the strongest are kept.
- **Numbers belong in the profile.** A song that needs something different gets a line in its
  profile, not a change to the code.
- **Listen to what was charted.** `project use-stems` puts the stems a draft was made from into the
  project.

### Timing

A note snaps to the part of the beat that fits it, out of those in `grid_divisions`: `[3]` is
triplets, `[4]` is sixteenths and `[3, 4]` allows either, one for each beat. Drums, guitar and bass
have one each.

Guitar and bass always snap. Drums snap if the project has one steady tempo, and otherwise go at the
exact time of each hit. Vocals never snap, as a voice does not follow the beat.

### The song itself

No setting has its unit in its name. Times are in seconds and loudness in decibels; the few lengths
in beats say so in `profiles/default.toml`.

`[song]` holds facts, not taste. Times are seconds into the audio, not on the project's ruler.

| Setting | What it does |
| -- | -- |
| `end` | Nothing is charted after this, such as a hidden track |
| `sections` | The `name` of each section and when it starts, `at`. `project outline` writes them into the project |
| `leads` | The moments when a lead guitar takes over; see [Guitar](#when-a-lead-guitar-takes-over) |
| `solo` | Who has a solo in a section: any of `"guitar"`, `"bass"` and `"drums"`. `chart energy` marks it |

A section can have its own choices for `guitar`. They are for a passage that is recorded or played
differently, not for changing the feel.

| A section where | Give it its own |
| -- | -- |
| The guitar is quiet or strummed lightly | `sensitivity`, `min_brush_share` |
| The guitar plays alone, or nearly | `attacks` |

`attacks` says what the strokes heard in the sound count for:

| `attacks` | What is charted |
| -- | -- |
| `ignored` | What the note detector hears, as everywhere else |
| `needed` | Only strums with a clear stroke, and strong strokes the detector missed |
| `enough` | Every clear stroke, even a light or muted one, at the song's usual pace |
| `quick` | The same, with room for strokes between the usual places of the grid |

The end of "You & Me" can be heard in two ways. `enough` makes it plain triplets, as its tab is
written. `quick` adds the light strums between them that are on the recording.

## Drums

Expert pro drums, from `audio split --from drums` and then `chart drums`.

### Where things go

| Played | Charted as | Changed by |
| -- | -- | -- |
| Kick | Kick |  |
| Snare, rim click | Red |  |
| Hi-hat, open or closed | Yellow cymbal | `cymbal_lanes` |
| Ride | Blue cymbal | `cymbal_lanes` |
| Crash | Green cymbal | `cymbal_lanes` |
| Toms | Green for the lowest, then blue, then yellow | `tom_lanes` |

- **A yellow, blue or green note is a cymbal unless a marker makes it a tom:** MIDI note 110 for
  yellow, 111 for blue and 112 for green. Some guides say the markers make cymbals. In YARG's `.mid`
  files they make toms.
- **Kits without cymbals need no other chart.** In YARG's 4-lane mode a cymbal note is played on the
  pad of its color.
- **Open hi-hats have no mark of their own.** They are charted like closed ones.
- **Not charted yet:** accents, ghost notes, rolls and the marker for double kick. A hi-hat closed
  with the foot is not told apart from one hit with a stick.

### How they are heard

1. **Hits.** Each piece's stem is searched for hits at least as strong as its `sensitivity`, a share
   of that piece's loudest. `leave_out` skips a piece.
2. **Ringing.** A piece with a `gates` entry must get `min_rise` louder than what already rings, and
   wait `hold` after its last hit. The rest drop a much weaker second hit, no more than
   `max_echo_share` as strong, that comes within `echo`.
3. **Leaks.** A tom heard as the snare is struck, and at least `min_leak` quieter, is the snare. In
   the same way, of a hi-hat and a ride heard together, one that much quieter is left out. A sound
   too low to be a tom is the kick.
4. **Snare and tom strokes that sound alike.** Splitting a kit can put a soft tom into the hi-hat's
   stem or the snare's. So those three stems are heard together, and each stroke is compared with
   those within 5 seconds of it. It is charted if it is no more than `max_below_around` quieter, and
   left out if not. One that rings at a pitch is a tom, and one that rattles is a snare. This needs
   all three stems.
5. **Tom lanes.** Toms are told apart by pitch, and each keeps one lane all song. Toms beyond the
   number of lanes share.
6. **Kicks that are struck.** A kick played backwards, or a deep hum, is as low as a kick but has no
   click. A kick whose click is more than `max_click_below_usual` weaker than usual, for how loud
   the kick is, is left out.
7. **Crashes with the kick.** A crash that seems to start just before a kick, and swells with it, is
   put on the kick. A second crash while the first still rings hardly gets louder. So if the ringing
   dips as a kick lands and comes back by `min_crash_surge`, as loud as a new crash, it was struck
   again.
8. **Two hands.** Of things struck together, the kick and the two strongest others are kept, one to
   a lane.
9. **Crowded cymbals.** Of cymbals closer than `fastest_cymbals`, the one struck with a drum is
   kept, or the strongest.

### If you hear this

| In the draft | Change |
| -- | -- |
| Hits missing on one piece | Lower its `sensitivity` |
| Extra hits on one piece | Raise its `sensitivity` |
| A ringing crash or tom charted again | Raise `min_rise` in its `gates` |
| A crash missing while another rings | Lower `min_rise` in `gates.crash` |
| Toms missing in a quick roll | Set `min_rise` to 0 in `gates.toms`, which switches the gate off, and raise the toms' `sensitivity` |
| Hi-hats missing where the snare is hit | Split the drums again with a model that hears them; see the kit models in `yarg-pipeline.example.toml` |
| A kick where only a low hum swells | Lower `max_click_below_usual` |
| Soft kicks missing | Raise `max_click_below_usual`, or lower the kick's `sensitivity` |
| The second of two quick crashes missing | Lower `min_crash_surge` |
| An extra crash where only the kick is hit | Raise `min_crash_surge` |
| Too many soft snare and tom notes | Lower `max_below_around` |
| Soft snare and tom strokes missing | Raise `max_below_around` |
| Snare hits also charted as toms | Lower `min_leak` |
| Hi-hats also charted as ride, or the other way round | Lower `min_leak` |
| Real toms missing where the snare is hit too | Raise `min_leak` |
| Toms pushing cymbals off the chart | Take the busy cymbal's lane out of `tom_lanes` |
| Cymbals jumping between lanes | Give them one lane in `cymbal_lanes` |
| Cymbals in awkward quick pairs | Raise `fastest_cymbals` |
| Triplets charted as sixteenths, or the reverse | Set `grid_divisions` to what the song uses |

## Guitar

Expert guitar, from `audio notes` and then `chart guitar`.

### What we chart

- **Chords mirror what is played.** Every chord has one shape for the whole song. A power chord is
  two lanes side by side, a full major or minor chord is three, and any other is two with a gap.
- **A chord stays a chord.** Where the hand would move too much, it moves less. It does not drop to
  single notes.
- **Higher on the neck is further right.** Chord changes and single notes go up the lanes when the
  pitch goes up.
- **Every strum counts**, up to `max_strum_rate`.
- **Light strums are the song's feel**, `light_strums`. `full` charts every strum of a chord alike.
  `two_notes` leaves the lowest note out of light ones, those at least `light_strum_drop` softer
  than usual.

### How it is heard

01. **Notes.** The note detector lists notes, and those it is less sure of than `sensitivity` are
    left out. It hears them `timing_offset` late, which is taken off.
02. **Leaks.** With `--rival <stem>`, a note must be `min_lead` louder in the guitar than in that
    instrument.
03. **Strums.** Notes within `together` are one strum. A fifth must sound by `min_fifth` to make a
    power chord.
04. **Which count.** Left out are strums over `max_below_usual` quieter than usual, those that do
    not make the stem `min_stroke` louder, and brushes of the strings that start less than
    `min_brush_share` of the sound of a chord close by.
05. **Chords.** A stretch is strummed chords if at least `chord_share` of it strikes several
    strings. Strums must differ by `chord_change_cost` to be a new chord, and stretches as alike as
    `chord_likeness` are the same one.
06. **Missed strokes.** A pick stroke as sharp as `min_repick` adds a repeat the detector missed.
    Strokes closer than `fastest_picking` are one.
07. **Strokes.** Where a section counts `attacks`, the sound must jump by `min_attack` for a stroke,
    and the strum is exactly there. A full band hides the strokes, so elsewhere they are ignored.
08. **Quick runs.** The hand cannot change chord within `min_change`. So in a run that quick the
    chord changes only on the beat, and the strum just before that is left out.
09. **Lanes for single notes.** `lane_hold` decides between following each step and keeping a pitch
    on its lane. `lane_range` is how much music around a note sets its range.
10. **Tails.** A note held for `min_sustain` or more has one.

### When a lead guitar takes over

By default the whole guitar stem is charted as one guitar. Where an electric comes forward for a
fill or a solo, the chart can follow its single notes instead:

1. `audio lead guitar.wav lead.wav` keeps what sits in the middle of the stem. A lead usually does,
   with the other guitars spread to the sides.
2. `audio notes lead.wav lead.json` lists its notes.
3. List the moments under `[song]`: `leads = [{ at = 48.8, end = 52.5 }]`.
4. Add `--lead lead.json` to `chart guitar`. Leave it out, and the other guitars are charted
   throughout, which makes it easy to compare the two.

Of notes that start together the strongest counts. One an octave or more from those around it is an
overtone or another guitar, and is left out. Up to `max_lead_rate` notes a second are charted.

### Chart one section again

`chart guitar --section outro` charts only that section of the profile. Every other Expert note
stays as it is in the project, including any you moved by hand. Run `chart easier` after it.

### If you hear this

| In the draft | Change |
| -- | -- |
| Strums missing | Lower `min_brush_share`, then `sensitivity` |
| Repeated strums missing | Lower `min_repick` |
| Strums you can't hear in a quiet section | Set `attacks = "needed"` for that section |
| Quick strums missing where the guitar is alone | Set `attacks = "quick"` for that section |
| Notes where the guitar is silent | Raise `sensitivity`, or use `--rival` for the instrument heard there |
| Strums missing in heavy distortion | Set `min_stroke` to 0 |
| Too fast to play | Lower `max_strum_rate` |
| Chords changing too often | Raise `chord_change_cost` |
| One chord in two shapes | Lower `chord_likeness` |
| Two chords in one shape | Raise `chord_likeness` |
| A riff of single notes charted as chords | Raise `chord_share` |
| The same riff on different lanes each time | Raise `lane_hold` |
| A run that stays on one lane | Lower `lane_hold` |
| Long strumming feels heavy | Try `light_strums = "two_notes"` |

## Bass

Expert bass, from `chart bass`. It needs only the stem.

### What we chart

- **Single notes**, one at a time.
- **Every note the bass plays, not a pattern.** A bass line repeats, but players add to it, so no
  bar is copied from another.
- **A new pitch is a new note however softly it comes. The same pitch again must be struck.**
- **A riff keeps its shape** when it moves to another chord.

### How it is heard

1. **Pitch.** The stem's pitch is followed from start to end. Each new one is a note.
2. **Repeats.** The same pitch again must make the body of the sound `min_stroke` louder and keep
   sounding. Fading tails, hum and the squeak of a release do not count.
3. **Which count.** Notes over `max_below_usual` quieter than usual are left out, as are the weakest
   beyond `max_note_rate`. Those closer than `fastest_picking` are one.
4. **Lanes and tails.** `lane_hold`, `lane_range` and `min_sustain` work as for guitar.

### If you hear this

| In the draft | Change |
| -- | -- |
| A repeated note charted once | Lower `min_stroke` |
| One long note charted twice | Raise `min_stroke` |
| Two notes where one is played, very close together | Raise `fastest_picking` |
| Quiet notes missing | Raise `max_below_usual` |
| Notes often land a little after the beat | Raise `timing_offset`: the bassist plays behind it |
| A riff that looks different each time | Raise `lane_hold` |
| A riff whose shape is lost on another chord | Lower `lane_range` |

If many notes are wrong, listen to the stem alone. A garbled one is best split again with another
model.

## Vocals

Lead vocals, from `lyrics find`, `lyrics time` and then `chart vocals`.

- **The words come from a file you can correct**, and each syllable is found in the recording.
- **A syllable is one note** unless its pitch moves by `min_slide_distance` and stays for
  `min_slide_time`.
- **A word whose note changes is split there.** With `split_at_note_changes`, "fly" on two notes is
  `fl-y`, and "small" is `sma-ll`. Without it, and within a longer word, later notes are marked `+`.
  "World" on three would be `wo-r-ld`.
- **A part of a longer word** starts where the note changes to its own, as the "er" of "together"
  does.
- **A part of a word too brief to sing** lasts until the note changes, or is joined to the next
  part.
- **A syllable starts where the voice does.** The speech model can hear a long vowel well after it
  starts. So a syllable starts where the voice came back after its last break. Where there is no
  break, a long vowel starts where the pitch last moved.
- **A note is held while the voice is heard**, even if it fades or its pitch is unclear. It stops
  where the voice drops suddenly or falls silent, so notes the singer cuts short stay short.
- **A word the speech model hardly heard** is put where the voice last came in before the next word.
- **A last consonant can have a note of its own.** Where a vowel is held long and its last consonant
  comes late, split the word there in the lyrics file, as in `ki-ds`. The consonants are then brief,
  at the end of the word.
- **A word with no clear pitch keeps the one before it.** That happens where the stem holds another
  note at the same time, and is worth correcting by hand.
- **Each line of the lyrics file is a phrase.**
- Words in brackets are left out, as they are usually backing vocals. Harmonies are not charted yet.

| In the draft | Change |
| -- | -- |
| A wrong word, one not sung, or one split badly | Correct the lyrics file, with a hyphen where it splits, and run `lyrics time` again |
| A slide charted as one note | Lower `min_slide_distance` or `min_slide_time` |
| One held note charted as several | Raise them |
| A phrase too long to sing in one breath | Split its line in the lyrics file |

## Hard, Medium and Easy

Made from Expert by `chart easier`, one part at a time. Bass has its own spacing, and any other part
gets guitar's. Drums have rules of their own, [below](#easier-drums), and `chart easier-drums`.

### What we chart

|  | Lanes | Notes at once | Keeps |
| -- | -- | -- | -- |
| Hard | All five | As Expert | Most strums. A quick one goes only where the hand must change shape for it |
| Medium | Green to blue | As Expert | About one a beat, at a medium tempo |
| Easy | Green to yellow | One | About one every two beats, at a medium tempo |

- **Each comes from the one above**, so a note in Easy is in every difficulty.
  [Energy phrases](#energy-solos-and-drum-fills) need that.

- **A shape always becomes the same easier shape**, and a change of chord still moves the hand the
  right way.

- **Which strums are kept is the song's feel**, `kept`. `steady` keeps those on the beat. `rhythm`
  keeps new chords and the strums that start a phrase, even off the beat. `--kept` tries one without
  changing the profile.

- **Bass keeps its quick moves.** A bass changes lanes all the time, so on Hard only a quick leap of
  three lanes or more makes way. Its Easy is sparser than guitar's, and its Medium and Easy are
  single notes.

How many notes each difficulty keeps follows two songs reduced by hand. Which beats they keep does
not, as those songs do not line up with REAPER's beats.

### Settings

`kept` is for the whole song. `[easier.guitar.hard]`, `[easier.bass.hard]` and the same for `medium`
and `easy` each have:

| Setting | What it does |
| -- | -- |
| `min_gap` | The least time between two strums. Raise it for fewer |
| `min_change_gap` | The same, where the hand changes shape |
| `min_move_lanes` | How many lanes a finger must go for that to count. Raise it to keep more quick moves |
| `lanes` | How many lanes are used, from green |
| `most_notes` | The most notes at once |

`chart easier` reads the Expert notes in the project, so notes placed by hand count. It replaces any
Hard, Medium and Easy notes already there.

### Easier drums

Made from Expert by `chart easier-drums`. Every hit kept stays in its lane, and each difficulty
comes from the one above.

|  | By hand at once | Keeps |
| -- | -- | -- |
| Hard | Two | Nearly everything. The second of two quick kicks goes |
| Medium | Two | The beat, and what comes between beats in a slower song |
| Easy | One | The beat, with a kick under some of it |

The song is laid down again, what matters most first, and each hit stays only if it fits around
those already there:

1. Crashes.
2. What is on the beat, so that no hole is left there.
3. What is between beats.

Within the last two, the snare comes first, then toms, cymbals and the kick. So **kicks go before
cymbals**.

Some songs are driven by the kick instead, which `driven_by` says. With `"kick"`, the kick comes
right after the snare, its own limit is off, and cymbals go first. It is one choice for the whole
song, and `--driven-by` tries one without changing the profile. Of two songs thinned by hand, one is
closer to each.

`[easier.drums.hard]`, and the same for `medium` and `easy`, each have:

| Setting | What it does |
| -- | -- |
| `min_gap` | The least time between two hits, unless they are together. Raise it for fewer |
| `min_kick_gap` | The least time between two kicks. Raise it for fewer |
| `most_hands` | The most struck by hand at once |

## Energy, solos and drum fills

Made by `chart energy`, for all the parts at once, when every difficulty is finished. It replaces
any energy and drum fills already there, and solos if the profile names some. It lists every phrase,
with its time in the project and whether it is **BAND-WIDE** or alone, and draws a map of the song:

```
PART GUITAR .......==......==....##....==
PART DRUMS  ...==......==..f.....##......
            each mark is a bar: # band-wide, = alone, s solo, f drum fill
```

There is no one right way to place energy. These are the rules we hold to, then the choices.

### Rules

- **Guitar, bass and drums have the very same phrase, or none at the same time.** Rock Band's tools
  refuse phrases that nearly coincide.
- **A band-wide phrase is on all three.** Vocals are never part of one, and may overlap anything.
- **A phrase and a solo have a note in every difficulty**, and so does the space between two
  phrases.
- **No part opens with energy.** Each plays for a while first, counted from its own first note, so
  one that comes in late does not open with it either.
- **A vocal phrase of energy is exactly one sung phrase.**
- **Drum fills are where a drummer can use energy.** They come after the second phrase, clear of
  energy and solos, and end on a downbeat that is struck.

### How places are chosen

1. The song is cut into equal stretches, as many as there should be phrases.
2. The band-wide phrases go first, spread over the song.
3. Each part gets a phrase in every stretch that has none, starting with the part that has fewest.
4. Of the places with room, the best starts and ends where the part pauses. It also counts to start
   on a bar line, a new section or a kick and crash, to be busy for that part, near the middle of
   its stretch and of about the usual length. None of these is needed.

**A phrase is a musical line, so there is no set length.** In "Stay" and "Liberi Fatali" phrases
last from 1 to 15 beats, and nearly all start after a pause and end at one. One is a single held
note.

### Settings

| Setting | What it does |
| -- | -- |
| `flow` | How often energy comes: `"scarce"`, `"balanced"` or `"generous"`. `--flow` tries one without changing the profile |
| `phrase_every` | About how often each part gets a phrase, for each flow |
| `fewest` | The least phrases a part gets, however short the song. The list warns if there was no room |
| `band_wide_share` | What share of a part's phrases is band-wide. The rest are its own |
| `fewest_band_wide` | The least band-wide phrases in the song |
| `usual_length` | The length phrases lean towards. Vocals go by the sung phrase instead |
| `shortest_length`, `longest_length` | The least and most a phrase lasts |
| `min_notes` | The least notes a phrase has on Expert. One note held for two beats or more is enough by itself |
| `min_gap` | The least between two phrases of a part |
| `runway` | The least a part plays before its first phrase. In five other charts the middle wait was about 20 beats |
| `crash_pull` | How much a phrase likes to start on a kick and crash. `0` ignores them |
| `fill_length` | How long a drum fill lasts |
| `fill_every` | The least time between two drum fills. Raise it for fewer |

Two charts made by hand, "Stay" and "Liberi Fatali", have a phrase about every 30 to 37 seconds on
each part, which is `"balanced"`.

The share of the song a part has energy for counts two bars for each phrase, as Rock Band does. The
bonus for a band-wide phrase comes on top.

### If you find this

| You find | Try |
| -- | -- |
| Energy runs out for long stretches | `flow = "generous"`, or a lower `phrase_every` |
| Energy is always there | `flow = "scarce"` |
| Phrases are too long, too short or too alike | `usual_length`, `shortest_length` and `longest_length` |
| Too many phrases start on a crash | Lower `crash_pull` |
| The first phrase comes too soon, or too late | `runway` |
| The band shares too much, or too little | `band_wide_share` |
| Drum fills come too often | Raise `fill_every` |

**Not done yet:** keys, and harmonies, which take their energy from the first harmony part.
