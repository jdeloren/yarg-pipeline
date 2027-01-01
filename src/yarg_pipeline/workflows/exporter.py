"""Makes a song folder from a finished project."""

import shutil
from collections.abc import Mapping
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import ClassVar

from yarg_pipeline.charting.profile import SongProfile
from yarg_pipeline.errors import PipelineError
from yarg_pipeline.workflows.finished_song import FinishedSong
from yarg_pipeline.yarg.details_file import DetailsFile
from yarg_pipeline.yarg.song_details import SongDetails
from yarg_pipeline.yarg.song_folder import SongFolder, SongReport


class Exporter:
    """Writes a project's chart, its stems and its details to a folder the game can load."""

    _AUDIO_FILES: ClassVar[Mapping[str, str]] = {
        "guitar": "guitar.ogg",
        "bass": "rhythm.ogg",
        "drums": "drums.ogg",
        "vocals": "vocals.ogg",
        FinishedSong.BACKING: "song.ogg",
    }
    _FILES_AT_ONCE = 3

    def __init__(self, project: Path, details: SongDetails, song: SongProfile) -> None:
        """Read a finished project, and take what its song is and where its sections are."""
        self._song = FinishedSong(project, details, song)

    def export(self, songs: Path, stems: Mapping[str, Path], *, replace: bool = False) -> tuple[Path, SongReport]:
        """Write the song into a folder of songs, and return where it is and how it checks out.

        A song already there is refused, or its files are written over if they are to be replaced.
        """
        song, cover = self._song, self._song.details.cover
        if not songs.is_dir():
            raise PipelineError(f"{songs} is not a folder")
        folder = songs / song.file_name
        if folder.exists() and not replace:
            raise PipelineError(f"{folder} already exists; say --replace to write over it")
        details_file = DetailsFile(song.details, song.charted_parts)
        folder.mkdir(exist_ok=True)
        song.export_midi(folder / "notes.mid")
        with ThreadPoolExecutor(self._FILES_AT_ONCE) as pool:
            writing = [
                pool.submit(song.audio.write, folder / self._AUDIO_FILES[name], sound)
                for name, sound in song.sounds(stems).items()
            ]
            for file in writing:
                file.result()
        text = details_file.text(length_s=song.length_s, preview_at_s=song.preview_at_s)
        (folder / DetailsFile.NAME).write_text(text, encoding="utf-8", newline="\n")
        if cover:
            shutil.copyfile(cover, folder / f"album{cover.suffix.lower()}")
        return folder, SongFolder(folder).check()
