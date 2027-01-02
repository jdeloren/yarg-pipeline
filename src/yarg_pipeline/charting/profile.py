"""How a song should be charted: the choices that are taste, not fact.

The defaults suit most songs. A profile file names only what a song does differently.
"""

import tomllib
from collections.abc import Mapping, Sequence
from difflib import get_close_matches
from itertools import pairwise
from pathlib import Path
from typing import Annotated, ClassVar, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator, model_validator

from yarg_pipeline.charting.attacks import Attacks
from yarg_pipeline.charting.drum_thinner import Driver
from yarg_pipeline.charting.energy_flow import EnergyFlow
from yarg_pipeline.charting.strum_chooser import KeptStrums
from yarg_pipeline.charting.strum_feel import LightStrums
from yarg_pipeline.errors import PipelineError

KitPiece = Literal["kick", "snare", "toms", "hi-hat", "ride", "crash"]
Cymbal = Literal["hi-hat", "ride", "crash"]
Soloist = Literal["guitar", "bass", "drums"]
Lane = Literal["yellow", "blue", "green"]
Positive = Annotated[float, Field(gt=0)]
Share = Annotated[float, Field(gt=0, le=1)]
GridDivisions = Annotated[tuple[Annotated[int, Field(gt=0)], ...], Field(min_length=1)]

_SENSITIVITY: Mapping[KitPiece, float] = {
    "kick": 0.30,
    "snare": 0.25,
    "toms": 0.30,
    "hi-hat": 0.25,
    "ride": 0.35,
    "crash": 0.50,
}
_PHRASE_EVERY_S: Mapping[EnergyFlow, float] = {
    EnergyFlow.SCARCE: 45,
    EnergyFlow.BALANCED: 32,
    EnergyFlow.GENEROUS: 20,
}
_CYMBAL_LANES: Mapping[Cymbal, Lane] = {"hi-hat": "yellow", "ride": "blue", "crash": "green"}


class Choices(BaseModel):
    """Frozen choices that refuse misspelled keys."""

    model_config = ConfigDict(frozen=True, extra="forbid", validate_default=True)

    @model_validator(mode="before")
    @classmethod
    def _names_are_known(cls, given: object) -> object:
        """Refuse a name that is not a setting, with the one it is most like."""
        for name in given if isinstance(given, dict) else ():
            if name not in cls.model_fields and (alike := get_close_matches(name, cls.model_fields, n=1)):
                raise ValueError(f"{name} is not a setting here; did you mean {alike[0]}?")
        return given


class Gate(Choices):
    """What a hit must do to count as new, not as the ringing of the last one.

    It must rise `min_rise` above what is already sounding, and come `hold` after the last hit.
    With a `min_rise` of 0 there is no gate.
    """

    min_rise: Annotated[float, Field(ge=0)]
    hold: Annotated[float, Field(ge=0)] = 0


_GATES: Mapping[KitPiece, Gate] = {
    "crash": Gate(min_rise=8, hold=0.25),
    "toms": Gate(min_rise=10, hold=0.1),
}


class DrumProfile(Choices):
    """How drums are charted.

    `sensitivity` is how strong a hit must be to be charted, as a share of that piece's loudest: lower
    charts more notes. Pieces in `leave_out` are not charted at all. `gates` are for pieces that ring;
    the rest have none. `grid_divisions` are the parts of a beat notes may snap to.
    `tom_lanes` are for the toms, from the lowest up; leave out a lane that busy cymbals need.
    A hit within `echo` of one on the same piece, and no more than `max_echo_share` as strong, is its echo.
    A tom heard as the snare is struck, and at least `min_leak` quieter, is the snare heard through.
    The same goes for a hi-hat and a ride heard together.
    A snare or tom is charted if it is at most `max_below_around` quieter than those around it, and left
    out if not; higher charts more soft strokes, and 0 charts what each stem has.
    A kick whose click is more than `max_click_below_usual` weaker than usual, for how loud it is, only
    swells and is left out; 0 keeps them all. A crash still ringing that dips as a kick lands, then comes back
    by `min_crash_surge`, is struck again; 0 never looks for one.
    Of cymbals closer than `fastest_cymbals`, one is charted: the one struck with a drum, or the stronger.
    """

    leave_out: frozenset[KitPiece] = frozenset()
    sensitivity: Mapping[KitPiece, Share] = {}
    gates: Mapping[KitPiece, Gate] = {}
    cymbal_lanes: Mapping[Cymbal, Lane] = {}
    tom_lanes: Annotated[tuple[Lane, ...], Field(min_length=1)] = ("green", "blue", "yellow")
    echo: Annotated[float, Field(ge=0)] = 0.12
    max_echo_share: Annotated[float, Field(ge=0, le=1)] = 0.5
    min_leak: Annotated[float, Field(ge=0)] = 8
    max_below_around: Annotated[float, Field(ge=0)] = 7
    max_click_below_usual: Annotated[float, Field(ge=0)] = 14
    min_crash_surge: Annotated[float, Field(ge=0)] = 2.5
    fastest_cymbals: Annotated[float, Field(ge=0)] = 0
    grid_divisions: GridDivisions = (3, 4, 6, 8)

    @field_validator("sensitivity")
    @classmethod
    def _fill_sensitivity(cls, chosen: Mapping[KitPiece, float]) -> Mapping[KitPiece, float]:
        """Add the default for each piece not chosen."""
        return {**_SENSITIVITY, **chosen}

    @field_validator("gates")
    @classmethod
    def _fill_gates(cls, chosen: Mapping[KitPiece, Gate]) -> Mapping[KitPiece, Gate]:
        """Add the default gates for pieces not chosen."""
        return {**_GATES, **chosen}

    @field_validator("cymbal_lanes")
    @classmethod
    def _fill_cymbal_lanes(cls, chosen: Mapping[Cymbal, Lane]) -> Mapping[Cymbal, Lane]:
        """Add the default for each cymbal not chosen."""
        return {**_CYMBAL_LANES, **chosen}


class GuitarProfile(Choices):
    """How guitar is charted.

    `sensitivity` is how sure the note detector must be of a note. Strums more than `max_below_usual`
    quieter than the song's usual one are left out, as are those where the stem does not get at least
    `min_stroke` louder; heavy distortion may need 0, which keeps them all. `min_lead` is how much
    louder a note must be in the guitar than in an instrument that leaks into it; below 0 it may be a little quieter.
    `timing_offset` is how late the detector hears a note. Notes within `together` are one strum, and
    `min_fifth` is how clearly a fifth must sound to make it a power chord.
    `min_repick` is how sharp a pick stroke must be to add a note the detector missed; lower adds more.
    At most `max_strum_rate` strums are charted in a second, or `max_lead_rate` notes of a lead guitar.
    Strokes closer than `fastest_picking` are one. Notes shorter than `min_sustain` have no tail.
    `attacks` is what the strokes heard in the sound itself count for. `ignored` charts what the note detector
    hears. `needed` also wants a stroke of `min_attack` for each strum. `enough` charts every clear stroke too,
    however light, and `quick` even those between the usual places of the grid. They suit a bare guitar, as a
    full band hides its strokes.
    Chords change no sooner than `min_change` after a strum of another.
    `min_brush_share` is how much sound a strum must start, as a share of a chord close by; 0 keeps every
    brushed string.
    `chord_change_cost` is how different strums must sound to be a new chord; higher changes less often.
    `chord_likeness` is how alike two stretches must sound to be one chord; lower makes fewer chords.
    `lane_hold` sets how the lanes of single notes move: a low one follows each step up or down, a high one
    keeps a pitch on the same lane, so a riff looks alike each time. `lane_range` is how far around a
    note the music is taken to set its range of lanes.
    `chord_share` is how much of a stretch must be struck several strings at once; higher charts more of a
    song as single notes.
    `light_strums` sets the feel of the whole song: `full` charts every strum of a chord alike, `two_notes`
    leaves the lowest note out of light ones. Those are at least `light_strum_drop` softer than usual.
    """

    sensitivity: Share = 0.4
    max_below_usual: Positive = 20
    min_stroke: Annotated[float, Field(ge=0)] = 1
    min_lead: float = -3
    timing_offset: Annotated[float, Field(ge=0)] = 0.025
    together: Positive = 0.05
    min_fifth: Positive = 10
    min_repick: Positive = 19
    fastest_picking: Positive = 0.11
    min_sustain: Positive = 0.75
    attacks: Attacks = Attacks.IGNORED
    min_attack: Positive = 12
    min_change: Annotated[float, Field(ge=0)] = 0.15
    min_brush_share: Annotated[float, Field(ge=0, le=1)] = 0.62
    chord_change_cost: Positive = 0.3
    chord_likeness: Share = 0.75
    chord_share: Share = 0.3
    light_strums: LightStrums = LightStrums.FULL
    light_strum_drop: Positive = 1.5
    max_strum_rate: Annotated[int, Field(gt=0)] = 6
    max_lead_rate: Annotated[int, Field(gt=0)] = 9
    lane_hold: Positive = 0.35
    lane_range: Positive = 16
    grid_divisions: GridDivisions = (3, 4, 6, 8)

    _QUICKEST_STRUM_S: ClassVar[float] = 0.07
    _MOST_QUICK_STRUMS_PER_S: ClassVar[int] = 10
    _FINEST_DIVISION: ClassVar[int] = 8

    def for_attacks(self) -> "GuitarProfile":
        """Return the choices with every stroke counting if they should, and places for quick ones if wanted."""
        if self.attacks not in (Attacks.ENOUGH, Attacks.QUICK):
            return self
        halves = {2 * division for division in self.grid_divisions if 2 * division <= self._FINEST_DIVISION}
        return self.model_copy(
            update={
                "min_brush_share": 0,
                "fastest_picking": self._QUICKEST_STRUM_S,
                "max_strum_rate": self._MOST_QUICK_STRUMS_PER_S,
                "grid_divisions": tuple(sorted({*self.grid_divisions, *halves}))
                if self.attacks is Attacks.QUICK
                else self.grid_divisions,
            }
        )


class BassProfile(Choices):
    """How bass is charted: as single notes, heard straight from its stem.

    A new pitch is always a new note. The same pitch again is one only where the stem gets at least
    `min_stroke` louder; lower charts softer ones. `timing_offset` is how far behind the beat the bassist
    plays. The other choices mean what they do for guitar; see `GuitarProfile`.
    """

    min_stroke: Positive = 2.5
    max_below_usual: Positive = 20
    timing_offset: Annotated[float, Field(ge=0)] = 0
    fastest_picking: Positive = 0.11
    min_sustain: Positive = 0.75
    max_note_rate: Annotated[int, Field(gt=0)] = 6
    lane_hold: Positive = 2
    lane_range: Positive = 2.5
    grid_divisions: GridDivisions = (3, 4, 6, 8)


class Level(Choices):
    """How hard an easier difficulty is.

    Its strums are at least `min_gap` apart, or `min_change_gap` where the hand changes shape and a finger
    goes `min_move_lanes` or more. They use the first `lanes` lanes, and hold at most `most_notes` at once.
    """

    min_gap: Annotated[float, Field(ge=0)]
    min_change_gap: Annotated[float, Field(ge=0)]
    min_move_lanes: Annotated[int, Field(ge=1, le=4)] = 1
    lanes: Annotated[int, Field(ge=1, le=5)]
    most_notes: Annotated[int, Field(ge=1, le=5)]


class GuitarLevels(Choices):
    """The easier difficulties of a part played in chords."""

    hard: Level = Level(min_gap=0.13, min_change_gap=0.3, lanes=5, most_notes=3)
    medium: Level = Level(min_gap=0.4, min_change_gap=0.4, lanes=4, most_notes=3)
    easy: Level = Level(min_gap=1.0, min_change_gap=1.0, lanes=3, most_notes=1)

    @property
    def by_name(self) -> Mapping[str, Level]:
        """Each difficulty by name, hardest first."""
        return {"hard": self.hard, "medium": self.medium, "easy": self.easy}


class BassLevels(GuitarLevels):
    """The easier difficulties of a bass, which moves from note to note all the time and so keeps quick moves."""

    hard: Level = Level(min_gap=0.13, min_change_gap=0.3, min_move_lanes=3, lanes=5, most_notes=2)
    medium: Level = Level(min_gap=0.4, min_change_gap=0.4, lanes=4, most_notes=1)
    easy: Level = Level(min_gap=1.5, min_change_gap=1.5, lanes=3, most_notes=1)


class DrumLevel(Choices):
    """How hard an easier difficulty of the drums is.

    Hits are together or at least `min_gap` apart, and kicks at least `min_kick_gap`, unless they
    drive the song. No more than `most_hands` are struck by hand at once.
    """

    min_gap: Annotated[float, Field(ge=0)]
    min_kick_gap: Annotated[float, Field(ge=0)]
    most_hands: Annotated[int, Field(ge=1, le=2)]


class DrumLevels(Choices):
    """The easier difficulties of the drums.

    `driven_by` is what drives the whole song, and stays longest: `cymbals` lets kicks go first, `kick` cymbals.
    """

    driven_by: Driver = Driver.CYMBALS
    hard: DrumLevel = DrumLevel(min_gap=0.13, min_kick_gap=0.25, most_hands=2)
    medium: DrumLevel = DrumLevel(min_gap=0.27, min_kick_gap=0.6, most_hands=2)
    easy: DrumLevel = DrumLevel(min_gap=0.5, min_kick_gap=1.2, most_hands=1)

    @property
    def by_name(self) -> Mapping[str, DrumLevel]:
        """Each difficulty by name, hardest first."""
        return {"hard": self.hard, "medium": self.medium, "easy": self.easy}


class EasierProfile(Choices):
    """How Hard, Medium and Easy are made from Expert.

    `kept` sets the feel of the whole song: `steady` keeps the strums on the beat, `rhythm` keeps those that
    start a phrase or a new chord, or ring on.
    """

    _BASS_PART: ClassVar[str] = "PART BASS"

    kept: KeptStrums = KeptStrums.STEADY
    guitar: GuitarLevels = GuitarLevels()
    bass: BassLevels = BassLevels()
    drums: DrumLevels = DrumLevels()

    def levels(self, part: str) -> Mapping[str, Level]:
        """Return the difficulties of a part with strings by name, hardest first."""
        return (self.bass if part == self._BASS_PART else self.guitar).by_name


class VocalsProfile(Choices):
    """How vocals are charted.

    A syllable is one note unless its pitch moves by `min_slide_distance` and stays for `min_slide_time`;
    lower either to follow the voice more closely. With `split_at_note_changes`, a word of one syllable is then
    split over its notes, as in fl-y; without it, the later notes are marked `+`.
    """

    min_slide_time: Positive = 0.15
    min_slide_distance: Positive = 1.5
    split_at_note_changes: bool = True


class EnergyProfile(Choices):
    """Where players earn energy, and where the drummer can use it.

    Each part gets a phrase about every `phrase_every`, by the song's `flow`, and at least `fewest`. Of those,
    `band_wide_share` are shared by guitar, bass and drums, and at least `fewest_band_wide`. A phrase is as long
    as the music makes it, near `usual_length` and from `shortest_length` to `longest_length`. It has `min_notes` or
    more, or is one held note, and is `min_gap` or more from that part's next. A part's first phrase comes
    `runway` or more after its first note. A kick and crash together
    are a good start, by `crash_pull`, but never needed. The drummer gets a fill of `fill_length` at most every
    `fill_every`, once there is energy to use.
    """

    flow: EnergyFlow = EnergyFlow.BALANCED
    phrase_every: Mapping[EnergyFlow, Positive] = _PHRASE_EVERY_S
    fewest: Annotated[int, Field(ge=1)] = 4
    band_wide_share: Annotated[float, Field(ge=0, le=1)] = 0.25
    fewest_band_wide: Annotated[int, Field(ge=1)] = 1
    usual_length: Positive = 7
    shortest_length: Positive = 1
    longest_length: Positive = 16
    min_notes: Annotated[int, Field(ge=1)] = 3
    min_gap: Annotated[float, Field(ge=0)] = 4
    runway: Annotated[float, Field(ge=0)] = 16
    crash_pull: Annotated[float, Field(ge=0)] = 0.5
    fill_length: Annotated[int, Field(gt=0)] = 4
    fill_every: Positive = 15

    @field_validator("phrase_every")
    @classmethod
    def _fill_phrase_every(cls, chosen: Mapping[EnergyFlow, float]) -> Mapping[EnergyFlow, float]:
        """Use the defaults for any flow not named."""
        return {**_PHRASE_EVERY_S, **chosen}


class SectionGuitar(Choices):
    """What a section's guitar does differently from the rest of the song; see `GuitarProfile`."""

    sensitivity: Share | None = None
    min_brush_share: Annotated[float, Field(ge=0, le=1)] | None = None
    attacks: Attacks | None = None


class Section(Choices):
    """A named section, when it starts, who has a solo in it, and any choices of its own."""

    name: Annotated[str, Field(pattern=r"^[a-z0-9_]+$")]
    at: Annotated[float, Field(ge=0)]
    guitar: SectionGuitar = SectionGuitar()
    solo: tuple[Soloist, ...] = ()


class Moment(Choices):
    """A stretch of the song, whatever section it is in."""

    at: Annotated[float, Field(ge=0)]
    end: Positive


class SongProfile(Choices):
    """What is true of a whole song. Times are seconds into its audio, whatever project it is in.

    Nothing is charted after `end`, such as a hidden track. `leads` are the moments when a lead guitar takes over.
    """

    end: Positive | None = None
    sections: tuple[Section, ...] = ()
    leads: tuple[Moment, ...] = ()

    def spans(self, names: Sequence[str]) -> list[tuple[float, float]]:
        """Return when each named section starts and ends."""
        if unknown := set(names) - {section.name for section in self.sections}:
            raise PipelineError(f"the profile has no section called {min(unknown)}")
        ordered = sorted(self.sections, key=lambda section: section.at)
        starts = [*(section.at for section in ordered), float("inf")]
        return [span for section, span in zip(ordered, pairwise(starts), strict=True) if section.name in names]


class ChartProfile(Choices):
    """How every part of a song is charted."""

    song: SongProfile = SongProfile()
    drums: DrumProfile = DrumProfile()
    guitar: GuitarProfile = GuitarProfile()
    bass: BassProfile = BassProfile()
    easier: EasierProfile = EasierProfile()
    vocals: VocalsProfile = VocalsProfile()
    energy: EnergyProfile = EnergyProfile()


def load_profile(path: Path | None) -> ChartProfile:
    """Read a profile file, or return the default profile if there is none."""
    if path is None:
        return ChartProfile()
    try:
        return ChartProfile.model_validate(tomllib.loads(path.read_text(encoding="utf-8")))
    except (OSError, tomllib.TOMLDecodeError, ValidationError) as error:
        raise PipelineError(f"{path} is not a usable profile: {error}") from error
