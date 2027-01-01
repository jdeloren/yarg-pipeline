"""A finished project together with what its song is."""

import re
from collections.abc import Mapping
from pathlib import Path
from typing import ClassVar

from yarg_pipeline.charting.profile import SongProfile
from yarg_pipeline.errors import PipelineError
from yarg_pipeline.reaper.charting_project import ChartingProject
from yarg_pipeline.yarg.song_audio import SongAudio
from yarg_pipeline.yarg.song_details import SongDetails
from yarg_pipeline.yarg.song_sound import SongSound


class FinishedSong:
    """What every kind of song file is made from: the chart, the sound and the details."""

    BACKING = "backing"
    _PLAYED: ClassVar[tuple[str, ...]] = ("guitar", "bass", "drums", "vocals")
    _CHORUS = "chorus"
    _COVER_TYPES: ClassVar[frozenset[str]] = frozenset({".png", ".jpg", ".jpeg"})
    _NOT_IN_A_NAME: ClassVar[re.Pattern[str]] = re.compile(r'[<>:"/\\|?*]')

    def __init__(self, project: Path, details: SongDetails, song: SongProfile) -> None:
        """Read a finished project, and take what its song is and where its sections are."""
        if details.cover and not (details.cover.is_file() and details.cover.suffix.lower() in self._COVER_TYPES):
            raise PipelineError(f"{details.cover} is not a .png or .jpg picture")
        self.details = details
        self._project = ChartingProject(project)
        self._project.finish_beat_track()
        self._song = song

    @property
    def file_name(self) -> str:
        """The artist and title, without what a file's name cannot have."""
        return self._NOT_IN_A_NAME.sub("", f"{self.details.artist} - {self.details.title}").rstrip(". ")

    @property
    def charted_parts(self) -> list[str]:
        """The parts there is something to play on."""
        return self._project.charted_parts

    @property
    def length_s(self) -> float:
        """How long the chart and its audio run."""
        return self._project.length_s

    @property
    def audio(self) -> SongAudio:
        """What mixes the song's stems into place."""
        return SongAudio(lead_in_s=self._project.song_start_s, length_s=self._project.length_s)

    @property
    def preview_at_s(self) -> float:
        """When the song list starts playing the song, in the chart's time."""
        at_s = self.details.preview_at_s
        if at_s is None:
            choruses = [section.at_s for section in self._song.sections if section.name.startswith(self._CHORUS)]
            at_s = min(choruses, default=0)
        return self._project.song_start_s + at_s

    def export_midi(self, target: Path) -> None:
        """Write the chart as a MIDI file."""
        self._project.export_midi(target)

    def sounds(self, stems: Mapping[str, Path]) -> dict[str, SongSound]:
        """Return the stem of each instrument, and as backing all the rest together with the count-in.

        Each is turned up or down as the song file says.
        """
        volume = self.details.volume
        sounds = {
            name: SongSound([stems[name]], turn_up_db=getattr(volume, name)) for name in self._PLAYED if name in stems
        }
        if rest := [file for name, file in stems.items() if name not in self._PLAYED]:
            sounds[self.BACKING] = SongSound(rest, self._project.count_in, volume.backing)
        return sounds
