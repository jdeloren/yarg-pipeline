"""A REAPER project laid out for charting: stems, a count-in, a beat track and a part per instrument."""

from collections.abc import Iterable
from pathlib import Path

from yarg_pipeline.errors import PipelineError
from yarg_pipeline.midi import Note
from yarg_pipeline.reaper.files import read_project, write_new_copy
from yarg_pipeline.reaper.project import Project
from yarg_pipeline.reaper.tempo_map import TempoMap


class ChartingProject:
    """A charting project read from a file, changed in memory and saved as a new copy."""

    _BEAT_TRACK = "BEAT"
    _COUNT_IN_TRACK = "COUNTIN"
    _BEATS_PER_BAR = 4
    _LEAD_IN_BEATS = 12
    _COUNT_IN_BEATS = (4, 6, 8, 9, 10, 11)
    _DOWNBEAT_PITCH = 12
    _UPBEAT_PITCH = 13
    _BEAT_NOTE_LENGTH = 1 / 4
    _SAME_START_DECIMALS = 4

    def __init__(self, source: Path) -> None:
        """Read a project."""
        self._source = source
        self._project = Project(read_project(source))

    @property
    def tempo_map(self) -> TempoMap:
        """Every tempo change in the project."""
        return self._project.tempo_map

    @property
    def stem_tracks(self) -> list[str]:
        """The tracks that hold the song's audio."""
        names = [name for name in self._project.track_names if name and name != self._COUNT_IN_TRACK]
        return [name for name in names if self._project.audio_positions_s(name)]

    @property
    def song_start_s(self) -> float:
        """When the song starts in the project. Its stems must all start together."""
        starts = [start for track in self.stem_tracks for start in self._project.audio_positions_s(track)]
        if not starts:
            raise PipelineError("the project has no audio stems")
        if len({round(start, self._SAME_START_DECIMALS) for start in starts}) > 1:
            raise PipelineError("the audio stems do not all start at the same time")
        return starts[0]

    def set_steady_tempo(self, bpm: float, *, first_beat_s: float) -> None:
        """Give the project one tempo, moving its stems and count-in onto the beat.

        `first_beat_s` is when the first beat falls in the song's own time.
        """
        beat_s = 60 / bpm
        self._project.replace_tempo(bpm)
        for track in self.stem_tracks:
            stem_count = len(self._project.audio_positions_s(track))
            self._project.move_audio(track, [self._LEAD_IN_BEATS * beat_s - first_beat_s] * stem_count)
        if self._COUNT_IN_TRACK in self._project.track_names:
            self._project.move_audio(self._COUNT_IN_TRACK, [beat * beat_s for beat in self._COUNT_IN_BEATS])

    def add_stem(self, name: str, audio: Path) -> None:
        """Add a muted track playing another stem of the song, in time with the others."""
        if name in self._project.track_names:
            raise PipelineError(f"the project already has a {name} track")
        if not audio.is_file() or audio.suffix.lower() not in {".wav", ".flac"}:
            raise PipelineError(f"{audio} is not a .wav or .flac file")
        _ = self.song_start_s
        self._project.add_audio_track(name, audio.resolve(), like=self.stem_tracks[-1])

    def replace_part(self, track: str, notes: Iterable[Note], *, length_s: float) -> None:
        """Replace the notes of an instrument's part."""
        self._project.replace_notes(track, notes, length_s=length_s)

    def rebuild_beat_track(self, *, length_s: float) -> None:
        """Write a downbeat to start each bar and an upbeat on every other beat, if there is a beat track."""
        if self._BEAT_TRACK not in self._project.track_names:
            return
        notes = [self._beat_note(beat) for beat in range(int(self.tempo_map.beat_at(length_s)))]
        self._project.replace_notes(self._BEAT_TRACK, notes, length_s=length_s)

    def save_copy(self, target: Path) -> None:
        """Write the project as a new file beside the one it was read from."""
        write_new_copy(self._source, target, self._project.text)

    def _beat_note(self, beat: int) -> Note:
        """Return the beat track's note for a beat."""
        pitch = self._UPBEAT_PITCH if beat % self._BEATS_PER_BAR else self._DOWNBEAT_PITCH
        return Note(beat, pitch, self._BEAT_NOTE_LENGTH)
