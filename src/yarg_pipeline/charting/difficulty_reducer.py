"""Makes the easier difficulties of a five-lane part from its Expert one."""

from collections.abc import Iterable

from yarg_pipeline.charting.charted_strum import ChartedStrum
from yarg_pipeline.charting.lane_squeezer import LaneSqueezer
from yarg_pipeline.charting.profile import EasierProfile
from yarg_pipeline.charting.strum_chooser import StrumChooser
from yarg_pipeline.midi import Note
from yarg_pipeline.reaper.tempo_map import TempoMap


class DifficultyReducer:
    """Makes Hard from Expert, Medium from Hard and Easy from Medium.

    So a note that Easy keeps is in every difficulty, as an energy phrase needs.
    """

    def __init__(self, profile: EasierProfile) -> None:
        """Take the charting choices."""
        self._profile = profile

    def reduced(self, notes: Iterable[Note], tempo_map: TempoMap) -> dict[str, list[ChartedStrum]]:
        """Return the strums of each easier difficulty, given the notes of a part."""
        strums = ChartedStrum.of(notes, "expert")
        easier = {}
        for difficulty, level in self._profile.levels.items():
            chooser = StrumChooser(self._profile.kept, level.min_gap_s, level.min_change_gap_s)
            kept = chooser.chosen(strums, [tempo_map.time_at(strum.beat) for strum in strums])
            strums = [strums[index] for index in kept]
            easier[difficulty] = LaneSqueezer(level.lanes, level.most_notes).squeezed(strums)
        return easier
