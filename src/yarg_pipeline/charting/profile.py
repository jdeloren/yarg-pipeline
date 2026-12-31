"""How a song should be charted: the choices that are taste, not fact.

The defaults suit most songs. A profile file names only what a song does differently.
"""

import tomllib
from collections.abc import Mapping
from pathlib import Path
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from yarg_pipeline.errors import PipelineError

KitPiece = Literal["kick", "snare", "toms", "hi-hat", "ride", "crash"]
Cymbal = Literal["hi-hat", "ride", "crash"]
CymbalLane = Literal["yellow", "blue", "green"]
Share = Annotated[float, Field(gt=0, le=1)]

_SENSITIVITY: Mapping[KitPiece, float] = {
    "kick": 0.30,
    "snare": 0.25,
    "toms": 0.30,
    "hi-hat": 0.25,
    "ride": 0.35,
    "crash": 0.50,
}
_CYMBAL_LANES: Mapping[Cymbal, CymbalLane] = {"hi-hat": "yellow", "ride": "blue", "crash": "green"}


class _Choices(BaseModel):
    """Frozen choices that refuse misspelled keys."""

    model_config = ConfigDict(frozen=True, extra="forbid", validate_default=True)


class Gate(_Choices):
    """What a hit must do to count as new, not as the ringing of the last one.

    It must rise `min_rise_db` above what is already sounding, and come `hold_s` after the last hit.
    """

    min_rise_db: Annotated[float, Field(ge=0)]
    hold_s: Annotated[float, Field(ge=0)]


_GATES: Mapping[KitPiece, Gate] = {"crash": Gate(min_rise_db=3, hold_s=0.25)}


class DrumProfile(_Choices):
    """How drums are charted.

    `sensitivity` is how strong a hit must be to be charted, as a share of that piece's loudest: lower
    charts more notes. `gates` are for pieces that ring; the rest have none. `grid_divisions` are the
    parts of a beat notes may snap to.
    """

    sensitivity: Mapping[KitPiece, Share] = {}
    gates: Mapping[KitPiece, Gate] = {}
    cymbal_lanes: Mapping[Cymbal, CymbalLane] = {}
    grid_divisions: Annotated[tuple[Annotated[int, Field(gt=0)], ...], Field(min_length=1)] = (3, 4, 6, 8)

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
    def _fill_cymbal_lanes(cls, chosen: Mapping[Cymbal, CymbalLane]) -> Mapping[Cymbal, CymbalLane]:
        """Add the default for each cymbal not chosen."""
        return {**_CYMBAL_LANES, **chosen}


class ChartProfile(_Choices):
    """How every part of a song is charted."""

    drums: DrumProfile = DrumProfile()


def load_profile(path: Path | None) -> ChartProfile:
    """Read a profile file, or return the default profile if there is none."""
    if path is None:
        return ChartProfile()
    try:
        return ChartProfile.model_validate(tomllib.loads(path.read_text(encoding="utf-8")))
    except (OSError, tomllib.TOMLDecodeError, ValidationError) as error:
        raise PipelineError(f"{path} is not a usable profile: {error}") from error
