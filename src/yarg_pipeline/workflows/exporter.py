"""Makes a song folder from a finished project."""

import re
import shutil
from collections.abc import Mapping
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import ClassVar

from yarg_pipeline.charting.profile import SongProfile
from yarg_pipeline.errors import PipelineError
from yarg_pipeline.reaper.charting_project import ChartingProject
from yarg_pipeline.yarg.details_file import DetailsFile
from yarg_pipeline.yarg.song_audio import SongAudio
from yarg_pipeline.yarg.song_details import SongDetails
from yarg_pipeline.yarg.song_folder import SongFolder, SongReport


class Exporter:
    """Writes a project's chart, its stems and its details to a folder the game can load."""

    _AUDIO_BY_STEM: ClassVar[Mapping[str, str]] = {
        "guitar": "guitar.ogg",
        "bass": "rhythm.ogg",
        "drums": "drums.ogg",
        "vocals": "vocals.ogg",
    }
    _BACKING = "song.ogg"
    _FILES_AT_ONCE = 3
    _CHORUS = "chorus"
    _COVER_TYPES: ClassVar[frozenset[str]] = frozenset({".png", ".jpg", ".jpeg"})
    _NOT_IN_A_NAME: ClassVar[re.Pattern[str]] = re.compile(r'[<>:"/\\|?*]')

    def __init__(self, project: Path, details: SongDetails, song: SongProfile) -> None:
        """Read a finished project, and take what its song is and where its sections are."""
        if details.cover and not (details.cover.is_file() and details.cover.suffix.lower() in self._COVER_TYPES):
            raise PipelineError(f"{details.cover} is not a .png or .jpg picture")
        self._project = ChartingProject(project)
        self._details = details
        self._song = song

    def export(self, songs: Path, stems: Mapping[str, Path], *, replace: bool = False) -> tuple[Path, SongReport]:
        """Write the song into a folder of songs, and return where it is and how it checks out.

        A song already there is refused, or its files are written over if they are to be replaced.
        """
        if not songs.is_dir():
            raise PipelineError(f"{songs} is not a folder")
        name = self._NOT_IN_A_NAME.sub("", f"{self._details.artist} - {self._details.title}").rstrip(". ")
        folder = songs / name
        if folder.exists() and not replace:
            raise PipelineError(f"{folder} already exists; say --replace to write over it")
        details_file = DetailsFile(self._details, self._project.charted_parts)
        folder.mkdir(exist_ok=True)
        self._project.export_midi(folder / "notes.mid")
        self._write_audio(folder, stems)
        text = details_file.text(length_s=self._project.length_s, preview_at_s=self._preview_at_s())
        (folder / DetailsFile.NAME).write_text(text, encoding="utf-8", newline="\n")
        if self._details.cover:
            shutil.copyfile(self._details.cover, folder / f"album{self._details.cover.suffix.lower()}")
        return folder, SongFolder(folder).check()

    def _write_audio(self, folder: Path, stems: Mapping[str, Path]) -> None:
        """Write each charted instrument's sound on its own, and all the rest together with the count-in."""
        audio = SongAudio(lead_in_s=self._project.song_start_s, length_s=self._project.length_s)
        rest = [file for stem, file in stems.items() if stem not in self._AUDIO_BY_STEM]
        with ThreadPoolExecutor(self._FILES_AT_ONCE) as pool:
            writing = [
                pool.submit(audio.write, folder / name, [stems[stem]])
                for stem, name in self._AUDIO_BY_STEM.items()
                if stem in stems
            ]
            if rest:
                writing.append(pool.submit(audio.write, folder / self._BACKING, rest, self._project.count_in))
            for file in writing:
                file.result()

    def _preview_at_s(self) -> float:
        """Return when the song list starts playing the song, in the chart's time."""
        at_s = self._details.preview_at_s
        if at_s is None:
            choruses = [section.at_s for section in self._song.sections if section.name.startswith(self._CHORUS)]
            at_s = min(choruses, default=0)
        return self._project.song_start_s + at_s
