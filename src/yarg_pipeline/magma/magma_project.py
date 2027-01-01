"""Writes the project file Magma compiles a song from."""

from collections.abc import Collection, Mapping
from pathlib import Path
from typing import ClassVar

from yarg_pipeline.errors import PipelineError
from yarg_pipeline.magma.genre import Genre
from yarg_pipeline.yarg.song_details import SongDetails


class MagmaProject:
    """A song's Magma project, its files all in one folder under these names."""

    NAME = "song.rbproj"
    MIDI = "notes.mid"
    COVER = "cover.bmp"
    VOICE = "voice.wav"
    _ENCODING = "latin-1"
    _TRACKS = ("drum_kit", "drum_kick", "drum_snare", "bass", "guitar", "vocals", "keys", "backing")
    _PARTS: ClassVar[Mapping[str, str]] = {
        "guitar": "guitar",
        "bass": "bass",
        "drum": "drums",
        "vocals": "vocals",
        "keys": "keys",
    }
    _SONG = """(
   'project'
   ('tool_version' "110411_A")
   ('project_version' 24)
   ('metadata'
      ('song_name' {title})
      ('artist_name' {artist})
      ('genre' '{genre}')
      ('sub_genre' 'subgenre_{kind}')
      ('year_released' {year})
      ('album_name' {album})
      ('author' {charter})
      ('release_label' "")
      ('country' 'ugc_country_us')
      ('price' 80)
      ('track_number' {track})
      ('has_album' 1)
   )
   ('gamedata'
      ('preview_start_ms' {preview_ms})
{ranks}
      ('vocal_scroll_speed' 2300)
      ('anim_tempo' 32)
      ('vocal_gender' '{singer}')
      ('vocal_percussion' 'tambourine')
      ('vocal_parts' {voices})
      ('guide_pitch_volume' -3.00)
   )
   ('languages' ('english' 1) ('french' 0) ('italian' 0) ('spanish' 0) ('german' 0) ('japanese' 0))
   ('destination_file' {target})
   ('midi' ('file' {midi}) ('autogen_theme' "ArenaRock.rbtheme"))
   ('dry_vox'
      ('part0' ('file' {voice}) ('enabled' {voices}))
      ('part1' ('file' "") ('enabled' 0))
      ('part2' ('file' "") ('enabled' 0))
      ('tuning_offset_cents' 0.00)
   )
   ('album_art' ('file' {cover}))
   ('tracks'
      ('drum_layout' 'drum_layout_kit')
{tracks}
   )
)
"""

    def __init__(self, details: SongDetails, parts: Collection[str]) -> None:
        """Take a song's details and the parts it has."""
        self._details = details
        self._levels = details.difficulty.levels(parts)

    def write(self, folder: Path, tracks: Mapping[str, Path], *, preview_at_s: float, target: Path) -> Path:
        """Write the project to the folder its files are in, for Magma to compile to a target."""
        details, genre = self._details, Genre.closest_to(self._details.genre)
        has_voice = self._levels["vocals"] is not None
        text = self._SONG.format(
            title=self._quoted(details.title),
            artist=self._quoted(details.artist),
            album=self._quoted(details.album),
            charter=self._quoted(details.charter),
            genre=genre.name,
            kind=genre.kind,
            year=details.year,
            track=details.track or 1,
            singer=details.singer,
            voices=int(has_voice),
            preview_ms=round(preview_at_s * 1000),
            ranks="\n".join(self._rank_lines()),
            tracks="\n".join(self._track_line(name, tracks.get(name)) for name in self._TRACKS),
            midi=self._path(folder / self.MIDI),
            cover=self._path(folder / self.COVER),
            voice=self._path(folder / self.VOICE) if has_voice else self._quoted(""),
            target=self._path(target),
        )
        file = folder / self.NAME
        try:
            file.write_text(text, encoding=self._ENCODING)
        except UnicodeEncodeError as error:
            unknown = error.object[error.start : error.end]
            raise PipelineError(f"Magma cannot write {unknown!r}; spell it another way in the song file") from error
        return file

    def _rank_lines(self) -> list[str]:
        """Return how hard each part is, counted from 1."""
        ranks = {name: (self._levels[part] or 0) + 1 for name, part in self._PARTS.items()}
        ranks |= {"pro_keys": 1, "band": self._details.difficulty.band + 1}
        return [f"      ('rank_{name}' {rank})" for name, rank in ranks.items()]

    def _track_line(self, name: str, audio: Path | None) -> str:
        """Return one of Magma's tracks, switched off if the song has nothing for it."""
        if audio is None:
            return f"      ('{name}' ('enabled' 0) ('channels' 0) ('pan') ('vol') ('file' \"\"))"
        sound = f"('channels' 2) ('pan' -1.00 1.00) ('vol' 0.00 0.00) ('file' {self._path(audio)})"
        return f"      ('{name}' ('enabled' 1) {sound})"

    @staticmethod
    def _quoted(text: str) -> str:
        """Return text as Magma reads it."""
        return '"' + text.replace('"', "\\q") + '"'

    @classmethod
    def _path(cls, path: Path) -> str:
        """Return a file's whole path as Magma reads it."""
        return cls._quoted(str(path.resolve()).replace("\\", "\\\\"))
