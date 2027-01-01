"""The guitar of a song, heard from its stem."""

from collections.abc import Sequence
from dataclasses import replace
from pathlib import Path

from yarg_pipeline.charting.grid import Grid
from yarg_pipeline.charting.guitar_part import GuitarPart
from yarg_pipeline.charting.profile import GuitarProfile
from yarg_pipeline.errors import PipelineError
from yarg_pipeline.transcription.bleed_filter import BleedFilter
from yarg_pipeline.transcription.notes import PlayedNote
from yarg_pipeline.transcription.repick_listener import RepickListener
from yarg_pipeline.transcription.strum import Strum
from yarg_pipeline.transcription.strum_listener import StrumListener


class Guitar:
    """An Expert five-lane guitar part, waiting to be heard in a stem and its notes."""

    track = "PART GUITAR"

    def __init__(
        self, stem: Path, notes: Sequence[PlayedNote], profile: GuitarProfile, *, rival: Path | None = None
    ) -> None:
        """Take the stem, its notes and, if another instrument leaks into it, that instrument's stem."""
        self._stem = stem
        self._notes = notes
        self._profile = profile
        self._rival = rival

    @property
    def grid(self) -> Grid:
        """The grid the strums snap to."""
        return Grid(self._profile.grid_divisions)

    def listen(self) -> GuitarPart:
        """Return a playable part: the guitar's own strums, no faster than the profile allows."""
        profile = self._profile
        notes = [note for note in self._notes if note.strength >= profile.sensitivity]
        if self._rival:
            notes = BleedFilter(self._stem, self._rival, min_lead_db=profile.min_lead_db).passed(notes)
        strums = self._strums(notes)
        if not strums:
            raise PipelineError("no guitar strums found")
        return GuitarPart(tuple(strums), profile.most_strums_per_s, profile.min_sustain_beats).playable()

    def _strums(self, notes: Sequence[PlayedNote]) -> list[Strum]:
        """Return the notes as strums at the time they were played, with any strokes the detector missed."""
        profile = self._profile
        listener = StrumListener(self._stem, together_s=profile.together_s, min_fifth_db=profile.min_fifth_db)
        on_time = [replace(s, start_s=max(0, s.start_s - profile.heard_late_s)) for s in listener.listen(notes)]
        repicks = RepickListener(
            self._stem, min_attack_db=profile.min_repick_db, fastest_picking_s=profile.fastest_picking_s
        )
        return repicks.completed(on_time)
