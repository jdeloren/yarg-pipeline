"""Drafts a drum part into a copy of a REAPER project."""

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from pathlib import Path

from yarg_pipeline.audio.tempo import SteadyTempo, steady_tempo
from yarg_pipeline.charting.drums import TOM_MARKER, DrumHit, draft_hits, playable
from yarg_pipeline.charting.profile import DrumProfile
from yarg_pipeline.charting.quantize import snap
from yarg_pipeline.errors import PipelineError
from yarg_pipeline.midi import Note, without_overlaps
from yarg_pipeline.reaper.files import read_project, require_new_copy, write_new_copy
from yarg_pipeline.reaper.project import Project
from yarg_pipeline.reaper.tempo_map import TempoMap

_DRUMS_TRACK = "PART DRUMS"
_BEAT_TRACK = "BEAT"
_COUNT_IN_TRACK = "COUNTIN"

_BEATS_PER_BAR = 4
_LEAD_IN_BEATS = 12
_COUNT_IN_BEATS = (4, 6, 8, 9, 10, 11)
_DOWNBEAT_PITCH, _UPBEAT_PITCH = 12, 13
_BEAT_NOTE_LENGTH = 1 / 4
_TAIL_S = 4
_MAX_DRIFT_S = 0.03
_SAME_START_DECIMALS = 4


@dataclass(frozen=True)
class DrumDraftRequest:
    """What to draft from, and where to.

    With `near_bpm`, a rough tempo, the copy gets one refined tempo, its stems line up with the beat and
    its notes snap to the grid. Without it the project's tempo map is kept, and each note goes at the
    exact time of its hit.
    """

    source: Path
    target: Path
    drum_stem: Path
    kit: Mapping[str, Path]
    near_bpm: float | None = None
    profile: DrumProfile = field(default_factory=DrumProfile)


@dataclass(frozen=True)
class DrumDraft:
    """What was drafted, with the new tempo if there is one."""

    hit_count: int
    tempo: SteadyTempo | None


def draft_drums(request: DrumDraftRequest) -> DrumDraft:
    """Write a copy of a project whose drums are a drafted Expert part."""
    require_new_copy(request.source, request.target)
    project = Project(read_project(request.source))
    tempo = None
    if request.near_bpm is not None:
        tempo = _usable_tempo(request.drum_stem, request.near_bpm)
        _set_steady_tempo(project, tempo)
    hits = draft_hits(request.kit, request.profile)
    if not hits:
        raise PipelineError("no drum hits found")
    song_start_s = _song_start_s(project)
    length_s = song_start_s + hits[-1].time_s + _TAIL_S
    placed = [replace(hit, time_s=hit.time_s + song_start_s) for hit in hits]
    if tempo:
        placed = _snapped(placed, project.tempo_map, request.profile.grid_divisions)
    notes = _drum_notes(placed, [project.tempo_map.beat_at(hit.time_s) for hit in placed])
    project.replace_notes(_DRUMS_TRACK, notes, length_s=length_s)
    if tempo and _BEAT_TRACK in project.track_names:
        beat_count = int(project.tempo_map.beat_at(length_s))
        project.replace_notes(_BEAT_TRACK, _beat_notes(beat_count), length_s=length_s)
    write_new_copy(request.source, request.target, project.text)
    return DrumDraft(len(placed), tempo)


def _usable_tempo(drum_stem: Path, near_bpm: float) -> SteadyTempo:
    """Refine a rough tempo, refusing a song that does not hold it."""
    tempo = steady_tempo(drum_stem, near_bpm)
    if tempo.worst_drift_s > _MAX_DRIFT_S:
        raise PipelineError(
            f"the song drifts {tempo.worst_drift_s * 1000:.0f} ms from a steady {tempo.bpm:.2f} BPM; "
            "leave out the tempo to keep the project's own tempo map"
        )
    return tempo


def _set_steady_tempo(project: Project, tempo: SteadyTempo) -> None:
    """Give a project one tempo, moving its stems and count-in onto the beat."""
    beat_s = 60 / tempo.bpm
    project.replace_tempo(tempo.bpm)
    for track in _stem_tracks(project):
        stem_count = len(project.audio_positions_s(track))
        project.move_audio(track, [_LEAD_IN_BEATS * beat_s - tempo.first_beat_s] * stem_count)
    if _COUNT_IN_TRACK in project.track_names:
        project.move_audio(_COUNT_IN_TRACK, [beat * beat_s for beat in _COUNT_IN_BEATS])


def _stem_tracks(project: Project) -> list[str]:
    """Return the tracks that hold the song's audio."""
    return [
        name for name in project.track_names if name and name != _COUNT_IN_TRACK and project.audio_positions_s(name)
    ]


def _song_start_s(project: Project) -> float:
    """Return when the stems start, refusing stems that do not start together."""
    starts = [start for track in _stem_tracks(project) for start in project.audio_positions_s(track)]
    if not starts:
        raise PipelineError("the project has no audio stems")
    if len({round(start, _SAME_START_DECIMALS) for start in starts}) > 1:
        raise PipelineError("the audio stems do not all start at the same time")
    return starts[0]


def _snapped(hits: Sequence[DrumHit], tempo_map: TempoMap, divisions: Sequence[int]) -> list[DrumHit]:
    """Move hits onto the grid, keeping it playable where that brings separate hits together."""
    beats = snap([tempo_map.beat_at(hit.time_s) for hit in hits], divisions)
    return playable(replace(hit, time_s=tempo_map.time_at(beat)) for hit, beat in zip(hits, beats, strict=True))


def _drum_notes(hits: Iterable[DrumHit], beats: Sequence[float]) -> list[Note]:
    """Return hits as notes at the given beats, with a marker over each tom."""
    placed = set()
    for hit, beat in zip(hits, beats, strict=True):
        placed.add((beat, hit.lane))
        if hit.is_tom:
            placed.add((beat, TOM_MARKER[hit.lane]))
    return without_overlaps(Note(beat, pitch) for beat, pitch in placed)


def _beat_notes(beat_count: int) -> list[Note]:
    """Return the beat track: a downbeat to start each bar, and an upbeat on every other beat."""
    return [
        Note(beat, _UPBEAT_PITCH if beat % _BEATS_PER_BAR else _DOWNBEAT_PITCH, _BEAT_NOTE_LENGTH)
        for beat in range(beat_count)
    ]
