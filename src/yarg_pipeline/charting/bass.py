"""The bass of a song, heard from its stem."""

from dataclasses import replace
from pathlib import Path

from yarg_pipeline.charting.fret_mapper import FretMapper
from yarg_pipeline.charting.grid import Grid
from yarg_pipeline.charting.guitar_part import GuitarPart
from yarg_pipeline.charting.profile import BassProfile
from yarg_pipeline.errors import PipelineError
from yarg_pipeline.transcription.bass_listener import BassListener
from yarg_pipeline.transcription.quiet_gate import QuietGate


class Bass:
    """An Expert five-lane bass part of single notes, waiting to be heard in a stem."""

    track = "PART BASS"

    def __init__(self, stem: Path, profile: BassProfile) -> None:
        """Take the stem and the charting choices."""
        self._stem = stem
        self._profile = profile

    @property
    def grid(self) -> Grid:
        """The grid the notes snap to."""
        return Grid(self._profile.grid_divisions)

    def listen(self) -> GuitarPart:
        """Return a playable part, no faster than the profile allows."""
        profile = self._profile
        listener = BassListener(self._stem, min_stroke=profile.min_stroke, fastest_picking=profile.fastest_picking)
        played = QuietGate(self._stem, max_below_usual=profile.max_below_usual).passed(listener.listen())
        if not played:
            raise PipelineError("no bass notes found")
        on_time = tuple(replace(note, start_s=max(0, note.start_s - profile.timing_offset)) for note in played)
        mapper = FretMapper(anchor_cost=profile.lane_hold, window_beats=profile.lane_range)
        return GuitarPart(on_time, profile.max_note_rate, profile.min_sustain, mapper).playable()
