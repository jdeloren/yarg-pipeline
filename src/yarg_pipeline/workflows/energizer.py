"""Adds energy, solos and drum fills to a finished chart."""

from collections.abc import Iterable, Sequence
from pathlib import Path

from yarg_pipeline.charting.drum_part import KICK, TOM_MARKER
from yarg_pipeline.charting.drums import Drums
from yarg_pipeline.charting.energy_plan import EnergyPlan, Span
from yarg_pipeline.charting.energy_planner import EnergyPlanner
from yarg_pipeline.charting.energy_report import EnergyReport
from yarg_pipeline.charting.played_part import PlayedPart
from yarg_pipeline.charting.profile import ChartProfile
from yarg_pipeline.midi import DIFFICULTY_BASE_PITCH, Note
from yarg_pipeline.reaper.charting_project import ChartingProject
from yarg_pipeline.reaper.files import require_new_copy


class Energizer:
    """Plans energy for a whole project, writes it into a copy, and says where it went."""

    _VOCALS = "PART VOCALS"
    _SUNG_PITCHES = range(36, 85)
    _SUNG_PHRASE_PITCH = 105
    _DRUMS = "PART DRUMS"

    def __init__(self, source: Path, target: Path, profile: ChartProfile) -> None:
        """Read a project whose parts are finished in every difficulty."""
        require_new_copy(source, target)
        self._target = target
        self._profile = profile
        self._project = ChartingProject(source)
        played = [part for track in EnergyPlanner.BAND if (part := self._struck(track))]
        sung = self._sung()
        self._parts = [*played, sung] if sung else played
        tempo_map, song_start_s = self._project.tempo_map, self._project.song_start_s
        self._sections = {
            round(tempo_map.beat_at(song_start_s + section.at_s)): section for section in profile.song.sections
        }

    def run(self) -> list[str]:
        """Write the copy, and return a report of what is in it."""
        planner = EnergyPlanner(
            self._profile.energy,
            self._parts,
            self._project.tempo_map,
            crashes=self._crashes(),
            sections=set(self._sections),
        )
        plan = planner.plan(self._solos())
        self._write(plan)
        names = {float(beat): section.name for beat, section in self._sections.items()}
        report = EnergyReport(plan, self._parts, self._project.tempo_map, names)
        return report.lines(self._profile.energy.fewest)

    def _write(self, plan: EnergyPlan) -> None:
        """Write a plan into the copy and save it. Solos placed by hand stay, unless the profile has some."""
        for track in plan.phrases:
            self._project.replace_markers(track, {plan.ENERGY_PITCH}, plan.energy_notes(track))
        for track in plan.solos:
            self._project.replace_markers(track, {plan.SOLO_PITCH}, plan.solo_notes(track))
        if self._DRUMS in plan.phrases:
            self._project.replace_markers(self._DRUMS, plan.FILL_PITCHES, plan.fill_notes())
        self._project.save_copy(self._target)

    def _struck(self, track: str) -> PlayedPart | None:
        """Return what an instrument plays, or nothing if it is not charted."""
        if track not in self._project.parts or not self._project.difficulty_notes(track, "expert"):
            return None
        hardest_first = sorted(DIFFICULTY_BASE_PITCH, key=lambda name: -DIFFICULTY_BASE_PITCH[name])
        by_difficulty = {name: self._project.difficulty_notes(track, name) for name in hardest_first}
        beats = {name: self._beats(note.beat for note in notes) for name, notes in by_difficulty.items()}
        return PlayedPart(track, beats, self._lengths(by_difficulty["expert"]))

    def _sung(self) -> PlayedPart | None:
        """Return what the singer sings, or nothing if vocals are not charted. Every difficulty has the same notes."""
        notes = self._project.notes(self._VOCALS) if self._VOCALS in self._project.parts else []
        phrases = sorted(
            Span(note.beat, note.beat + note.length_beats) for note in notes if note.pitch == self._SUNG_PHRASE_PITCH
        )
        sung = [note for note in notes if note.pitch in self._SUNG_PITCHES]
        if not sung or not phrases:
            return None
        beats = {"expert": self._beats(note.beat for note in sung)}
        return PlayedPart(self._VOCALS, beats, self._lengths(sung), tuple(phrases))

    def _crashes(self) -> set[float]:
        """Return the beats where a kick and a crash land together."""
        notes = self._project.notes(self._DRUMS) if self._DRUMS in self._project.parts else []
        lane = Drums.LANE_BY_COLOR[self._profile.drums.cymbal_lanes["crash"]]
        struck = {
            pitch: set(self._beats(note.beat for note in notes if note.pitch == pitch))
            for pitch in (KICK, lane, TOM_MARKER[lane])
        }
        return (struck[KICK] & struck[lane]) - struck[TOM_MARKER[lane]]

    def _solos(self) -> dict[str, tuple[Span, ...]]:
        """Return the sections the profile calls solos, by track."""
        tempo_map, song_start_s = self._project.tempo_map, self._project.song_start_s
        solos: dict[str, tuple[Span, ...]] = {}
        for section in self._sections.values():
            [(start_s, end_s)] = self._profile.song.spans([section.name])
            last_s = min(end_s, tempo_map.time_at(max(part.hardest[-1] for part in self._parts) + 1) - song_start_s)
            span = Span(*(round(tempo_map.beat_at(song_start_s + time_s)) for time_s in (start_s, last_s)))
            for player in section.solo:
                track = f"PART {player.upper()}"
                solos[track] = (*solos.get(track, ()), span)
        return solos

    def _lengths(self, notes: Sequence[Note]) -> tuple[float, ...]:
        """Return how long the notes on each beat last, in order."""
        longest: dict[float, float] = {}
        for note in notes:
            longest[note.beat] = max(note.length_beats, longest.get(note.beat, 0))
        return tuple(longest[beat] for beat in sorted(longest))

    def _beats(self, beats: Iterable[float]) -> tuple[float, ...]:
        """Return beats in order, each once."""
        return tuple(sorted(set(beats)))
