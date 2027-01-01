"""The guitar of a song, heard from its stem."""

from collections.abc import Sequence
from dataclasses import replace
from pathlib import Path

from yarg_pipeline.charting.attacks import Attacks
from yarg_pipeline.charting.fret_mapper import FretMapper
from yarg_pipeline.charting.grid import Grid
from yarg_pipeline.charting.guitar_part import GuitarPart
from yarg_pipeline.charting.passage import Passage
from yarg_pipeline.charting.profile import GuitarProfile, Section
from yarg_pipeline.charting.quick_runs import QuickRuns
from yarg_pipeline.charting.strum_feel import StrumFeel
from yarg_pipeline.errors import PipelineError
from yarg_pipeline.transcription.attack_listener import AttackListener
from yarg_pipeline.transcription.bleed_filter import BleedFilter
from yarg_pipeline.transcription.brush_filter import BrushFilter
from yarg_pipeline.transcription.chord_finder import ChordFinder
from yarg_pipeline.transcription.lead_line import LeadLine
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
        lead: LeadLine | None = None,
    ) -> None:
        """Take the stem, its notes and, if another instrument leaks into it, that instrument's stem.

        A section may have choices of its own, and a lead guitar may take over for a while.
        """
        self._lead = lead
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
            notes = BleedFilter(self._stem, self._rival, min_lead=profile.min_lead).passed(notes)
        strums = self._lead.over(self._strums(notes)) if self._lead else self._strums(notes)
        if not strums:
            raise PipelineError("no guitar strums found")
        feel = StrumFeel(profile.light_strums, profile.light_strum_drop)
        weighed = tuple(StrumWeigher(self._stem).weighed(strums))
        mapper = FretMapper(anchor_cost=profile.lane_hold, window_beats=profile.lane_range)
        return GuitarPart(
            weighed,
            profile.max_strum_rate,
            profile.min_sustain,
            mapper,
            feel,
            self._paces,
            QuickRuns(profile.min_change),
        ).playable()

    def _strums(self, notes: Sequence[PlayedNote]) -> list[Strum]:
        """Return the notes as strums at the time they were played, with any strokes the detector missed."""
        profile = self._profile
        chords = ChordFinder(
            change_cost=profile.chord_change_cost,
            likeness=profile.chord_likeness,
            chord_share=profile.chord_share,
        )
        heard = chords.labelled(self._heard(notes), notes)
        on_time = self._on_time(heard)
        repicks = RepickListener(self._stem, min_attack=profile.min_repick, fastest_picking=profile.fastest_picking)
        return repicks.completed(on_time)

    def _on_time(self, strums: Sequence[Strum]) -> list[Strum]:
        """Return the strums when they were played: where the sound jumps, or a little before they were heard."""
        timed: list[Strum] = []
        for start_s, end_s, profile in self._passages:
            offset_s = profile.timing_offset
            within = [strum for strum in strums if start_s <= strum.start_s - offset_s < end_s]
            if profile.attacks is Attacks.IGNORED:
                timed += [replace(strum, start_s=max(0, strum.start_s - offset_s)) for strum in within]
                continue
            attacks = AttackListener(
                self._stem,
                min_attack=profile.min_attack,
                hears_picks=profile.attacks is not Attacks.NEEDED,
            )
            timed += attacks.completed(attacks.timed(within), profile.fastest_picking)
        return timed

    def _heard(self, notes: Sequence[PlayedNote]) -> list[Strum]:
        """Return the strums of the whole song, each section heard with its own choices."""
        return [
            strum
            for start_s, end_s, profile in self._passages
            for strum in self._struck(notes, profile)
            if start_s <= strum.start_s - profile.timing_offset < end_s
        ]

    @property
    def _paces(self) -> tuple[Passage, ...]:
        """The pace and the grid of each moment of lead guitar, then of each run of sections with the same choices."""
        leads = (
            Passage(start_s, end_s, self._profile.max_lead_rate, self.grid)
            for start_s, end_s in (self._lead.moments if self._lead else ())
        )
        sections = (
            Passage(start_s, end_s, profile.max_strum_rate, Grid(profile.grid_divisions))
            for start_s, end_s, profile in self._passages
        )
        return (*leads, *sections)

    @property
    def _passages(self) -> list[tuple[float, float, GuitarProfile]]:
        """When each run of sections with the same choices starts and ends, and those choices."""
        passages = [(float("-inf"), self._profile.for_attacks())]
        for section in sorted(self._sections, key=lambda section: section.at):
            profile = self._profile.model_copy(update=section.guitar.model_dump(exclude_none=True)).for_attacks()
            if profile != passages[-1][1]:
                passages.append((section.at, profile))
        ends = [*(start_s for start_s, _ in passages[1:]), float("inf")]
        return [(start_s, end_s, profile) for (start_s, profile), end_s in zip(passages, ends, strict=True)]

    def _struck(self, notes: Sequence[PlayedNote], profile: GuitarProfile) -> list[Strum]:
        """Return the strums to chart when the whole song is heard with the same choices."""
        listener = StrumListener(self._stem, together=profile.together, min_fifth=profile.min_fifth)
        gate = QuietGate(self._stem, max_below_usual=profile.max_below_usual)
        brushes = BrushFilter(
            min_share=profile.min_brush_share, chord_share=profile.chord_share, same_stroke_s=profile.fastest_picking
        )
        sure = [note for note in notes if note.strength >= profile.sensitivity]
        strokes = StrokeFilter(self._stem, min_stroke=profile.min_stroke)
        return strokes.passed(brushes.passed(gate.passed(listener.listen(sure)), notes))
