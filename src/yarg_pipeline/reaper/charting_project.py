"""A REAPER project laid out for charting: stems, a count-in, a beat track and a part per instrument."""

import re
from collections.abc import Callable, Container, Iterable, Mapping
from functools import partial
from math import ceil
from pathlib import Path

import soundfile as sf

from yarg_pipeline.errors import PipelineError
from yarg_pipeline.midi import DIFFICULTY_BASE_PITCH, LANES_PER_DIFFICULTY, Note
from yarg_pipeline.reaper.files import read_project, write_new_copy, write_new_project
from yarg_pipeline.reaper.midi_export import MidiExport
from yarg_pipeline.reaper.project import Project
from yarg_pipeline.reaper.tempo_map import TempoMap


class ChartingProject:
    """A charting project read from a file, changed in memory and saved as a new copy."""

    _PART = "PART "
    _BEAT_TRACK = "BEAT"
    _EVENTS_TRACK = "EVENTS"
    _COUNT_IN_TRACK = "COUNTIN"
    _MUSIC_END_BEATS = 1
    _BEATS_PER_BAR = 4
    _LEAD_IN_BEATS = 12
    _COUNT_IN_BEATS = (4, 6, 8, 9, 10, 11)
    _DOWNBEAT_PITCH = 12
    _UPBEAT_PITCH = 13
    _BEAT_NOTE_LENGTH = 1 / 4
    _SAME_START_DECIMALS = 4
    _SHOW_TRACKS = (_EVENTS_TRACK, _BEAT_TRACK, "VENUE")
    _FIVE_LANE_PARTS = ("PART GUITAR", "PART BASS", "PART DRUMS", "PART KEYS")
    _SUNG_PARTS = ("PART VOCALS", "HARM1", "HARM2", "HARM3")
    _SUNG_PITCHES = range(36, 85)

    def __init__(self, source: Path) -> None:
        """Read a project."""
        self._source = source
        self._project = Project(read_project(source), source.parent)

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

    @property
    def parts(self) -> list[str]:
        """The tracks that hold MIDI, such as each instrument's part."""
        return self._project.midi_tracks

    @property
    def length_s(self) -> float:
        """How long the project runs, from its start to the end of the song."""
        return self.song_start_s + min(self._project.audio_length_s(track) for track in self.stem_tracks)

    @property
    def count_in(self) -> list[tuple[float, Path]]:
        """When each sound of the count-in plays, and its file."""
        if self._COUNT_IN_TRACK not in self._project.track_names:
            return []
        track = self._COUNT_IN_TRACK
        return list(zip(self._project.audio_positions_s(track), self._project.audio_files(track), strict=True))

    @property
    def charted_parts(self) -> list[str]:
        """The parts with something to play, as templates carry empty ones."""
        struck = [
            part for part in self._FIVE_LANE_PARTS if part in self.parts and self.difficulty_notes(part, "expert")
        ]
        sung = [
            part
            for part in self._SUNG_PARTS
            if part in self.parts and any(note.pitch in self._SUNG_PITCHES for note in self.notes(part))
        ]
        return [*struck, *sung]

    def export_midi(self, target: Path) -> None:
        """Write the charted parts, and what goes on around them, as a MIDI file."""
        export = MidiExport(self.tempo_map)
        end_beat = self.tempo_map.beat_at(self.length_s)
        for track in (*self.charted_parts, *(name for name in self._SHOW_TRACKS if name in self.parts)):
            export.add(track, self._project.midi_lines(track), end_beat=end_beat)
        export.save(target)

    def begin_song(self, stems: Mapping[str, Path], *, bpm: float, first_beat_s: float) -> None:
        """Make this the start of another song: its stems at its tempo, and nothing charted.

        Each stem goes below the part named after it, and the rest below those. `first_beat_s` is when the
        first bar starts in the song's own time.
        """
        for track in self.stem_tracks:
            self._project.remove_track(track)
        self._project.remove_markers()
        length_s = min(sf.info(audio).duration for audio in stems.values())
        below = None
        for name, audio in stems.items():
            part = f"{self._PART}{name.upper()}"
            below = part if part in self.parts else below
            self._project.add_song_track(name.upper(), audio.resolve(), length_s=length_s, after=below)
            below = name.upper()
        self.set_steady_tempo(bpm, first_beat_s=first_beat_s)
        for track in self.parts:
            self._project.replace_notes(track, [], length_s=self.length_s)
        self.rebuild_beat_track(length_s=self.length_s)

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

    def expert_times_s(self, track: str) -> list[float]:
        """Return when a part's Expert notes start, in the song's own time."""
        lowest = DIFFICULTY_BASE_PITCH["expert"]
        beats = self._project.note_beats(track, range(lowest, lowest + LANES_PER_DIFFICULTY))
        tempo_map, song_start_s = self.tempo_map, self.song_start_s
        return [tempo_map.time_at(beat) - song_start_s for beat in beats]

    def retime(
        self, bpm: float, *, first_beat_s: float, moves: Mapping[str, Callable[[float], float]], otherwise_s: float
    ) -> None:
        """Give the project one tempo, and move what is charted to new times in the song.

        `moves` says, for each part, where a time goes. Every other track moves by `otherwise_s`.
        """
        old_map, old_start_s = self.tempo_map, self.song_start_s
        tracks = [track for track in self._project.midi_tracks if track != self._BEAT_TRACK]
        song_length_s = self._project.audio_length_s(self.stem_tracks[0])
        self.set_steady_tempo(bpm, first_beat_s=first_beat_s)
        new_map, new_start_s = self.tempo_map, self.song_start_s

        def moved(beat: float, move: Callable[[float], float]) -> float:
            """Return the new beat of something, by way of its time in the song."""
            return new_map.beat_at(move(old_map.time_at(beat) - old_start_s) + new_start_s)

        for track in tracks:
            move = moves.get(track, lambda time_s: time_s + otherwise_s)
            self._project.move_events(track, partial(moved, move=move), length_s=new_start_s + song_length_s)
        self.rebuild_beat_track(length_s=new_start_s + song_length_s)

    def add_stem(self, name: str, audio: Path) -> None:
        """Add a muted track playing another stem of the song, in time with the others."""
        if name in self._project.track_names:
            raise PipelineError(f"the project already has a {name} track")
        if not audio.is_file() or audio.suffix.lower() not in {".wav", ".flac"}:
            raise PipelineError(f"{audio} is not a .wav or .flac file")
        _ = self.song_start_s
        self._project.add_audio_track(name, audio.resolve(), like=self.stem_tracks[-1])

    def use_stems(self, stems: Mapping[str, Path]) -> None:
        """Play these stems, each on the track named after it, so that what is heard is what was charted.

        Where several tracks are for one stem, the first is heard and the rest are muted. A stem without a
        track gets one.
        """
        for name, audio in stems.items():
            tracks = [track for track in self.stem_tracks if re.search(rf"\b{re.escape(name)}\b", track, re.IGNORECASE)]
            if not tracks:
                tracks = [name.upper()]
                self.add_stem(tracks[0], audio)
            for track in tracks:
                self._project.play_audio(track, audio.resolve(), is_muted=track != tracks[0])

    def replace_part(
        self, track: str, notes: Iterable[Note], *, length_s: float, lyrics: Iterable[tuple[float, str]] = ()
    ) -> None:
        """Replace the notes of a part, and the words on them."""
        self._project.replace_notes(track, notes, length_s=length_s, lyrics=lyrics)

    def notes(self, track: str) -> list[Note]:
        """Return the notes of a part."""
        return self._project.notes(track)

    def difficulty_notes(self, track: str, difficulty: str) -> list[Note]:
        """Return the notes of one difficulty of a part."""
        lowest = DIFFICULTY_BASE_PITCH[difficulty]
        return [note for note in self.notes(track) if lowest <= note.pitch < lowest + LANES_PER_DIFFICULTY]

    def replace_difficulty(self, track: str, difficulty: str, notes: Iterable[Note]) -> None:
        """Replace the notes of one difficulty of a part, leaving the rest of the part alone."""
        lowest = DIFFICULTY_BASE_PITCH[difficulty]
        self._project.add_notes(track, notes, instead_of=range(lowest, lowest + LANES_PER_DIFFICULTY))

    def replace_markers(self, track: str, pitches: Container[int], markers: Iterable[Note]) -> None:
        """Replace the notes of some pitches that mark a part, such as its energy, leaving the rest alone."""
        self._project.add_notes(track, markers, instead_of=pitches)

    def outline(self, sections: Mapping[str, float], *, end_s: float | None = None) -> None:
        """Write where the song's sections start and where it ends, and cut its stems there.

        Times are in the song's own time. Without an end, the song lasts as long as its audio.
        """
        start_s = self.song_start_s
        end_s = min(end_s or float("inf"), *(self._project.audio_length_s(track) for track in self.stem_tracks))
        if late := [name for name, at_s in sections.items() if at_s >= end_s]:
            raise PipelineError(f"{late[0]} starts after the song ends")
        end_beat = self.tempo_map.beat_at(start_s + end_s)
        texts = [
            (self.tempo_map.beat_at(start_s), "[music_start]"),
            *((round(self.tempo_map.beat_at(start_s + at_s)), f"[prc_{name}]") for name, at_s in sections.items()),
            (end_beat - self._MUSIC_END_BEATS, "[music_end]"),
            (end_beat, "[end]"),
        ]
        self._project.replace_texts(
            self._EVENTS_TRACK, texts, length_s=start_s + end_s, keep={self._EVENTS_TRACK, "[crowd_normal]"}
        )
        self.rebuild_beat_track(length_s=start_s + end_s)
        self.end_together(end_s)

    def finish_beat_track(self) -> None:
        """Carry the beat track on to the last beat of the song, leaving its other beats alone."""
        if self._BEAT_TRACK not in self.parts:
            return
        marked = [note.beat for note in self.notes(self._BEAT_TRACK)]
        missing = range(int(max(marked, default=-1)) + 1, ceil(self.tempo_map.beat_at(self.length_s)))
        self._project.add_notes(self._BEAT_TRACK, [self._beat_note(beat) for beat in missing], instead_of=())

    def end_together(self, end_s: float | None = None) -> None:
        """End every track when the song does, after `end_s` or else with its audio."""
        length_s = min(end_s or float("inf"), *(self._project.audio_length_s(track) for track in self.stem_tracks))
        for track in self.stem_tracks:
            self._project.shorten_audio(track, length_s)
        for track in self._project.midi_tracks:
            self._project.end_midi(track, self.song_start_s + length_s)

    def rebuild_beat_track(self, *, length_s: float) -> None:
        """Write a downbeat to start each bar and an upbeat on every other beat, if there is a beat track."""
        if self._BEAT_TRACK not in self._project.track_names:
            return
        notes = [self._beat_note(beat) for beat in range(ceil(self.tempo_map.beat_at(length_s)))]
        self._project.replace_notes(self._BEAT_TRACK, notes, length_s=length_s)

    def save_new(self, target: Path) -> None:
        """Write the project as a new file in any folder, its count-in played from where it is now."""
        if count_in := self.count_in:
            self._project.move_files(self._COUNT_IN_TRACK, [sound.resolve() for _, sound in count_in])
        write_new_project(target, self._project.text)

    def save_copy(self, target: Path) -> None:
        """Write the project as a new file beside the one it was read from."""
        write_new_copy(self._source, target, self._project.text)

    def _beat_note(self, beat: int) -> Note:
        """Return the beat track's note for a beat."""
        pitch = self._UPBEAT_PITCH if beat % self._BEATS_PER_BAR else self._DOWNBEAT_PITCH
        return Note(beat, pitch, self._BEAT_NOTE_LENGTH)
