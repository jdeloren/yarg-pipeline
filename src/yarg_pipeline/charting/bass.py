"""The bass of a song, heard from its stem."""

from collections.abc import Sequence
from dataclasses import replace
from pathlib import Path

from yarg_pipeline.charting.fret_mapper import FretMapper
from yarg_pipeline.charting.grid import Grid
from yarg_pipeline.charting.guitar_part import GuitarPart
from yarg_pipeline.charting.profile import BassProfile
from yarg_pipeline.errors import PipelineError
from yarg_pipeline.transcription.lone_note_listener import LoneNoteListener
from yarg_pipeline.transcription.notes import PlayedNote
from yarg_pipeline.transcription.quiet_gate import QuietGate
from yarg_pipeline.transcription.repick_listener import RepickListener
from yarg_pipeline.transcription.stroke_filter import StrokeFilter


class Bass:
    """An Expert five-lane bass part of single notes, waiting to be heard in a stem and its notes."""

    track = "PART BASS"

    def __init__(self, stem: Path, notes: Sequence[PlayedNote], profile: BassProfile) -> None:
        """Take the stem, its notes and the charting choices."""
        self._stem = stem
        self._notes = notes
        self._profile = profile

    @property
    def grid(self) -> Grid:
        """The grid the notes snap to."""
        return Grid(self._profile.grid_divisions)

    def listen(self) -> GuitarPart:
        """Return a playable part, no faster than the profile allows."""
        profile = self._profile
        sure = [note for note in self._notes if note.strength >= profile.sensitivity]
        heard = LoneNoteListener(together_s=profile.together_s).listen(sure)
        loud = QuietGate(self._stem, max_below_usual_db=profile.max_below_usual_db).passed(heard)
        struck = StrokeFilter(self._stem, min_stroke_db=profile.min_stroke_db).passed(loud)
        on_time = [replace(note, start_s=max(0, note.start_s - profile.heard_late_s)) for note in struck]
        repicks = RepickListener(
            self._stem, min_attack_db=profile.min_repick_db, fastest_picking_s=profile.fastest_picking_s
        )
        played = tuple(repicks.completed(on_time))
        if not played:
            raise PipelineError("no bass notes found")
        mapper = FretMapper(anchor_cost=profile.lane_hold, window_beats=profile.lane_range_beats)
        return GuitarPart(played, profile.most_notes_per_s, profile.min_sustain_beats, mapper).playable()
