"""Makes a Rock Band CON file from a finished project."""

import re
import shutil
from collections.abc import Mapping
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import ClassVar

from yarg_pipeline.charting.profile import SongProfile
from yarg_pipeline.config import MagmaSettings
from yarg_pipeline.errors import PipelineError
from yarg_pipeline.magma.cover_picture import CoverPicture
from yarg_pipeline.magma.magma_audio import MagmaAudio
from yarg_pipeline.magma.magma_compiler import MagmaCompiler
from yarg_pipeline.magma.magma_project import MagmaProject
from yarg_pipeline.magma.onyx import Onyx
from yarg_pipeline.magma.song_listing import SongListing
from yarg_pipeline.workflows.finished_song import FinishedSong
from yarg_pipeline.yarg.song_details import SongDetails
from yarg_pipeline.yarg.song_sound import SongSound


class ConMaker:
    """Has Magma compile a song, then packs what it made the way Rock Band and YARG load it."""

    _TRACKS: ClassVar[Mapping[str, str]] = {
        "guitar": "guitar",
        "bass": "bass",
        "drums": "drum_kit",
        "vocals": "vocals",
        FinishedSong.BACKING: "backing",
    }
    _FILES_AT_ONCE = 3
    _ENDING = "_rb3con"
    # A file's name can have 40 letters in a CON file, and the cover's ends in 14 of its own.
    _LONGEST_NAME = 26
    _NOT_IN_A_SHORT_NAME: ClassVar[re.Pattern[str]] = re.compile(r"[^a-z0-9]")

    def __init__(self, project: Path, details: SongDetails, song: SongProfile, programs: MagmaSettings) -> None:
        """Read a finished project, and take what its song is, where its sections are, and where the programs are."""
        if not details.cover:
            raise PipelineError("Magma needs a cover: add cover to the song file")
        self._song = FinishedSong(project, details, song)
        self._cover = CoverPicture(details.cover)
        self._compiler = MagmaCompiler(programs.compiler)
        self._onyx = Onyx(programs.onyx)

    def make(self, folder: Path, stems: Mapping[str, Path], *, replace: bool = False) -> tuple[Path, list[str]]:
        """Write the CON file to a folder, and return where it is and what Magma remarked on."""
        if not folder.is_dir():
            raise PipelineError(f"{folder} is not a folder")
        target = folder / f"{self._song.file_name}{self._ENDING}"
        if target.exists() and not replace:
            raise PipelineError(f"{target} already exists; say --replace to write over it")
        with TemporaryDirectory() as temporary:
            work = Path(temporary)
            compiled, packed = work / "song.rba", work / "packed"
            project = self._write_project(work, stems, compiled)
            remarks = self._compiler.compile(project, compiled)
            self._onyx.unpack(compiled, work / "unpacked")
            self._onyx.pack(self._arrange(work / "unpacked", work / "arranged"), packed)
            shutil.copyfile(packed, target)
        return target, remarks

    def _write_project(self, work: Path, stems: Mapping[str, Path], compiled: Path) -> Path:
        """Write everything Magma compiles from, and return its project."""
        song, audio = self._song, MagmaAudio(self._song.audio)
        project = MagmaProject(song.details, song.charted_parts)
        song.export_midi(work / MagmaProject.MIDI)
        self._cover.write_bitmap(work / MagmaProject.COVER)
        if "vocals" in stems:
            audio.write_voice(work / MagmaProject.VOICE, SongSound([stems["vocals"]]))
        with ThreadPoolExecutor(self._FILES_AT_ONCE) as pool:
            writing = {
                self._TRACKS[name]: pool.submit(audio.write_track, self._TRACKS[name], work, sound)
                for name, sound in song.sounds(stems).items()
            }
            tracks = {name: file.result() for name, file in writing.items()}
        return project.write(work, tracks, preview_at_s=song.preview_at_s, target=compiled)

    def _arrange(self, unpacked: Path, arranged: Path) -> Path:
        """Lay Magma's files out under the names a CON file has them by, and return the folder."""
        details = self._song.details
        name = self._NOT_IN_A_SHORT_NAME.sub("", f"{details.title}{details.artist}".lower())[: self._LONGEST_NAME]
        if not name:
            raise PipelineError("the title and artist need a letter from a to z or a digit between them")
        songs = arranged / "songs"
        song = songs / name
        (song / "gen").mkdir(parents=True)
        listing = (unpacked / "songs.dta").read_text(SongListing.ENCODING)
        listing = SongListing(details, self._song.charted_parts).finish(listing, name, turn_up_db=MagmaAudio.QUIETER_DB)
        (songs / "songs.dta").write_text(listing, SongListing.ENCODING)
        shutil.copyfile(unpacked / "audio.mogg", song / f"{name}.mogg")
        shutil.copyfile(unpacked / "notes.mid", song / f"{name}.mid")
        shutil.copyfile(unpacked / "song.milo", song / "gen" / f"{name}.milo_xbox")
        (song / "gen" / f"{name}_keep.png_xbox").write_bytes(self._cover.texture())
        return arranged
