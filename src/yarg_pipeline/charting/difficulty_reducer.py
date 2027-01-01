"""Makes the easier difficulties of a five-lane part from its Expert one."""

from collections.abc import Iterable, Mapping

from yarg_pipeline.charting.charted_strum import ChartedStrum
from yarg_pipeline.charting.lane_squeezer import LaneSqueezer
from yarg_pipeline.charting.profile import Level
from yarg_pipeline.charting.strum_chooser import KeptStrums, StrumChooser
from yarg_pipeline.midi import Note
from yarg_pipeline.reaper.tempo_map import TempoMap


class DifficultyReducer:
    """Makes Hard from Expert, Medium from Hard and Easy from Medium.

    So a note that Easy keeps is in every difficulty, as an energy phrase needs.
    """

    def __init__(self, kept: KeptStrums, levels: Mapping[str, Level]) -> None:
        """Take which strums matter most, and how hard each difficulty is, hardest first."""
        self._kept = kept
        self._levels = levels

    def reduced(self, notes: Iterable[Note], tempo_map: TempoMap) -> dict[str, list[ChartedStrum]]:
        """Return the strums of each easier difficulty, given the notes of a part."""
        strums = ChartedStrum.of(notes, "expert")
        easier = {}
        for difficulty, level in self._levels.items():
            chooser = StrumChooser(self._kept, level.min_gap_s, level.min_change_gap_s, level.min_move_lanes)
            kept = chooser.chosen(strums, [tempo_map.time_at(strum.beat) for strum in strums])
            strums = [strums[index] for index in kept]
            easier[difficulty] = LaneSqueezer(level.lanes, level.most_notes).squeezed(strums)
        return easier
