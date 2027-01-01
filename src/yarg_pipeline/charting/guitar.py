"""The guitar of a song, heard from its stem."""

from collections.abc import Sequence
from dataclasses import replace
from pathlib import Path

from yarg_pipeline.charting.fret_mapper import FretMapper
from yarg_pipeline.charting.grid import Grid
from yarg_pipeline.charting.guitar_part import GuitarPart
from yarg_pipeline.charting.profile import GuitarProfile, Section
from yarg_pipeline.charting.strum_feel import StrumFeel
from yarg_pipeline.errors import PipelineError
from yarg_pipeline.transcription.bleed_filter import BleedFilter
from yarg_pipeline.transcription.brush_filter import BrushFilter
from yarg_pipeline.transcription.chord_finder import ChordFinder
from yarg_pipeline.transcription.notes import PlayedNote
from yarg_pipeline.transcription.quiet_gate import QuietGate
from yarg_pipeline.transcription.repick_listener import RepickListener
from yarg_pipeline.transcription.stroke_filter import StrokeFilter
from yarg_pipeline.transcription.strum import Strum
from yarg_pipeline.transcription.strum_listener import StrumListener
from yarg_pipeline.transcription.strum_weigher import StrumWeigher


class Guitar:
    """An Expert five-lane guitar part, waiting to be heard in a stem and its notes."""

    track = "PART GUITAR"

    def __init__(
        self,
        stem: Path,
        notes: Sequence[PlayedNote],
        profile: GuitarProfile,
        *,
        rival: Path | None = None,
        sections: Sequence[Section] = (),
    ) -> None:
        """Take the stem, its notes and, if another instrument leaks into it, that instrument's stem.

        A section may have choices of its own.
        """
        self._sections = sections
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
        notes = self._notes
        if self._rival:
            notes = BleedFilter(self._stem, self._rival, min_lead_db=profile.min_lead_db).passed(notes)
        strums = self._strums(notes)
        if not strums:
            raise PipelineError("no guitar strums found")
        feel = StrumFeel(profile.light_strums, profile.light_strum_db)
        weighed = tuple(StrumWeigher(self._stem).weighed(strums))
        mapper = FretMapper(anchor_cost=profile.lane_hold, window_beats=profile.lane_range_beats)
        return GuitarPart(weighed, profile.most_strums_per_s, profile.min_sustain_beats, mapper, feel).playable()

    def _strums(self, notes: Sequence[PlayedNote]) -> list[Strum]:
        """Return the notes as strums at the time they were played, with any strokes the detector missed."""
        profile = self._profile
        chords = ChordFinder(
            change_cost=profile.chord_change_cost,
            likeness=profile.chord_likeness,
            chord_share=profile.chord_share,
        )
        heard = chords.labelled(self._heard(notes), notes)
        on_time = [replace(s, start_s=max(0, s.start_s - profile.heard_late_s)) for s in heard]
        repicks = RepickListener(
            self._stem, min_attack_db=profile.min_repick_db, fastest_picking_s=profile.fastest_picking_s
        )
        return repicks.completed(on_time)

    def _heard(self, notes: Sequence[PlayedNote]) -> list[Strum]:
        """Return the strums of the whole song, each section heard with its own choices."""
        passages = self._passages
        ends = [*(start_s for start_s, _ in passages[1:]), float("inf")]
        return [
            strum
            for (start_s, profile), end_s in zip(passages, ends, strict=True)
            for strum in self._struck(notes, profile)
            if start_s <= strum.start_s - profile.heard_late_s < end_s
        ]

    @property
    def _passages(self) -> list[tuple[float, GuitarProfile]]:
        """When each run of sections with the same choices starts, and those choices."""
        passages = [(float("-inf"), self._profile)]
        for section in sorted(self._sections, key=lambda section: section.at_s):
            profile = self._profile.model_copy(update=section.guitar.model_dump(exclude_none=True))
            if profile != passages[-1][1]:
                passages.append((section.at_s, profile))
        return passages

    def _struck(self, notes: Sequence[PlayedNote], profile: GuitarProfile) -> list[Strum]:
        """Return the strums to chart when the whole song is heard with the same choices."""
        listener = StrumListener(self._stem, together_s=profile.together_s, min_fifth_db=profile.min_fifth_db)
        gate = QuietGate(self._stem, max_below_usual_db=profile.max_below_usual_db)
        brushes = BrushFilter(
            min_share=profile.min_brush_share, chord_share=profile.chord_share, same_stroke_s=profile.fastest_picking_s
        )
        sure = [note for note in notes if note.strength >= profile.sensitivity]
        strokes = StrokeFilter(self._stem, min_stroke_db=profile.min_stroke_db)
        return strokes.passed(brushes.passed(gate.passed(listener.listen(sure)), notes))
