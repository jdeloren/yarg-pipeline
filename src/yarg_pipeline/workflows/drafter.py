"""Builds a charted copy of a REAPER project, one instrument at a time."""

from collections.abc import Sequence
from pathlib import Path

from yarg_pipeline.audio.tempo_finder import SteadyTempo
from yarg_pipeline.charting.instrument import Instrument
from yarg_pipeline.errors import PipelineError
from yarg_pipeline.midi import Note
from yarg_pipeline.reaper.charting_project import ChartingProject
from yarg_pipeline.reaper.files import require_new_copy


class Drafter:
    """Builds a charted copy of a project: add each instrument, then save.

    With a steady tempo, the copy's stems line up with the beat and its notes snap to the grid. Without
    one the project's tempo map is kept, and each note goes at the exact time it is played, unless the
    project has one steady tempo or is said to be `on_grid`.
    """

    _TAIL_S = 4
    _MAX_DRIFT_S = 0.03
    # A note this little before a section belongs to it.
    _EARLY_S = 0.05

    def __init__(
        self,
        source: Path,
        target: Path,
        tempo: SteadyTempo | None = None,
        *,
        on_grid: bool = False,
        end_s: float | None = None,
        only: Sequence[tuple[float, float]] = (),
    ) -> None:
        """Open a project to copy, refusing a tempo the song does not hold. Nothing is charted after `end_s`.

        If `only` has spans of the song, Expert notes outside them stay as they are, and so do other difficulties.
        """
        require_new_copy(source, target)
        self._target = target
        self._project = ChartingProject(source)
        self._has_new_tempo = tempo is not None
        self._is_on_grid = on_grid or self._has_new_tempo or self._project.tempo_map.is_steady
        self._end_s = float("inf") if end_s is None else end_s
        self._only = only
        self._length_s = 0.0
        if tempo:
            self._require_steady(tempo)
            self._project.set_steady_tempo(tempo.bpm, first_beat_s=tempo.first_beat_s)

    def add(self, instrument: Instrument) -> int:
        """Chart an instrument, and return how many times it is struck."""
        part = instrument.listen().until(self._end_s)
        if not len(part):
            raise PipelineError(f"{instrument.track} has nothing before the song ends")
        part = part.delayed(self._project.song_start_s)
        length_s = min(part.end_s + self._TAIL_S, self._project.song_start_s + self._end_s)
        if self._is_on_grid:
            part = part.snapped(self._project.tempo_map, instrument.grid)
        tempo_map = self._project.tempo_map
        notes = part.notes(tempo_map)
        if self._only:
            self._redraft(instrument.track, notes)
        else:
            self._project.replace_part(instrument.track, notes, length_s=length_s, lyrics=part.lyrics(tempo_map))
        self._length_s = max(self._length_s, length_s)
        return len(part)

    def save(self) -> None:
        """Write the copy, with every track as long as the song."""
        if not self._length_s:
            raise PipelineError("add an instrument before saving")
        if self._has_new_tempo:
            self._project.rebuild_beat_track(length_s=self._length_s)
        self._project.end_together(None if self._end_s == float("inf") else self._end_s)
        self._project.save_copy(self._target)

    def _redraft(self, track: str, notes: Sequence[Note]) -> None:
        """Replace only the Expert notes in the spans to chart again."""
        tempo_map, song_start_s = self._project.tempo_map, self._project.song_start_s
        spans = [
            tuple(tempo_map.beat_at(song_start_s + time_s - self._EARLY_S) for time_s in span) for span in self._only
        ]

        def is_within(note: Note) -> bool:
            """Return whether a note is in one of the spans."""
            return any(first <= note.beat < last for first, last in spans)

        kept = [note for note in self._project.difficulty_notes(track, "expert") if not is_within(note)]
        self._project.replace_difficulty(track, "expert", [*kept, *filter(is_within, notes)])

    def _require_steady(self, tempo: SteadyTempo) -> None:
        """Refuse a tempo the song strays too far from."""
        if tempo.worst_drift_s > self._MAX_DRIFT_S:
            raise PipelineError(
                f"the song drifts {tempo.worst_drift_s * 1000:.0f} ms from a steady {tempo.bpm:.2f} BPM; "
                "leave out the tempo to keep the project's own tempo map"
            )
