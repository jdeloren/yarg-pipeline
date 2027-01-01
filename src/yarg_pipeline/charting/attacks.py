"""What the strokes heard in a stem's sound count for."""

from enum import StrEnum


class Attacks(StrEnum):
    """Whether a strum needs a stroke in the sound, or a stroke is a strum by itself.

    `quick` also counts the strokes between the usual places of the grid.
    """

    IGNORED = "ignored"
    NEEDED = "needed"
    ENOUGH = "enough"
    QUICK = "quick"
