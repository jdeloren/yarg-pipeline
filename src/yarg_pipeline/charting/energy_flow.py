"""How often a song gives its players energy."""

from enum import StrEnum


class EnergyFlow(StrEnum):
    """How often energy comes, from a song that is hard to keep it going in to one where it nearly lasts."""

    SCARCE = "scarce"
    BALANCED = "balanced"
    GENEROUS = "generous"
