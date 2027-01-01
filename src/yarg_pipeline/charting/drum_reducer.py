"""Makes the easier difficulties of the drums from the Expert ones."""

from collections.abc import Iterable, Mapping

from yarg_pipeline.charting.charted_strum import ChartedStrum
from yarg_pipeline.charting.drum_part import TOM_MARKER
from yarg_pipeline.charting.drum_thinner import Driver, DrumThinner
from yarg_pipeline.charting.profile import DrumLevel
from yarg_pipeline.midi import DIFFICULTY_BASE_PITCH, Note
from yarg_pipeline.reaper.tempo_map import TempoMap


class DrumReducer:
    """Makes Hard from Expert, Medium from Hard and Easy from Medium. Every hit kept stays in its lane."""

    def __init__(self, driver: Driver, levels: Mapping[str, DrumLevel]) -> None:
        """Take what drives the song, and how hard each difficulty is, hardest first."""
        self._driver = driver
        self._levels = levels

    def reduced(self, notes: Iterable[Note], tempo_map: TempoMap) -> dict[str, list[ChartedStrum]]:
        """Return the hits of each easier difficulty, given the notes of the part."""
        notes = list(notes)
        hits = ChartedStrum.of(notes, "expert")
        markers = {
            drum - DIFFICULTY_BASE_PITCH["expert"]: [note for note in notes if note.pitch == marker]
            for drum, marker in TOM_MARKER.items()
        }
        toms = {
            (hit.beat, lane)
            for hit in hits
            for lane in hit.lanes
            if any(note.beat <= hit.beat < note.beat + note.length_beats for note in markers.get(lane, []))
        }
        easier = {}
        for difficulty, level in self._levels.items():
            thinner = DrumThinner(self._driver, level.min_gap_s, level.min_kick_gap_s, level.most_hands)
            hits = thinner.thinned(hits, [tempo_map.time_at(hit.beat) for hit in hits], tom_beats=toms)
            easier[difficulty] = hits
        return easier
