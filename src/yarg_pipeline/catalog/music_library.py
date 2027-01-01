"""Finds songs in your own music."""

from collections.abc import Iterator, Sequence
from pathlib import Path
from typing import ClassVar

import mutagen
from mutagen.flac import FLAC
from mutagen.id3 import ID3

from yarg_pipeline.catalog.found_song import Cover, FoundSong


class MusicLibrary:
    """Folders of music, read by the tags in the files. A folder on a drive that is not there is passed over."""

    _SUFFIXES: ClassVar[frozenset[str]] = frozenset({".flac", ".mp3", ".m4a", ".ogg", ".opus"})
    _COVER_NAMES: ClassVar[tuple[str, ...]] = ("cover", "folder", "front", "album")
    _PICTURES: ClassVar[dict[str, str]] = {".jpg": ".jpg", ".jpeg": ".jpg", ".png": ".png"}
    _NOT_A_COMPILATION: ClassVar[frozenset[str]] = frozenset({"", "0"})

    def __init__(self, folders: Sequence[Path]) -> None:
        """Take the folders to search, in any order."""
        self._folders = [folder for folder in folders if folder.is_dir()]
        self.missing = [folder for folder in folders if not folder.is_dir()]

    def find(self, artist: str, title: str) -> FoundSong | None:
        """Return a song from the first album it was on, or None if there is none but a compilation."""
        songs = [song for song in self._songs(artist, title) if not song.is_compilation]
        return min(songs, key=lambda song: (song.year or float("inf"), song.cover is None), default=None)

    def _songs(self, artist: str, title: str) -> Iterator[FoundSong]:
        """Yield every copy of a song."""
        wanted = FoundSong.plain(title)
        for folder in self._folders:
            for file in folder.rglob("*"):
                if file.suffix.lower() in self._SUFFIXES and wanted in FoundSong.plain(file.stem):
                    song = self._read(file)
                    if song and (FoundSong.plain(song.title), FoundSong.plain(song.artist)) == (
                        wanted,
                        FoundSong.plain(artist),
                    ):
                        yield song

    def _read(self, file: Path) -> FoundSong | None:
        """Return what a file's tags say, or None if they do not name its song, artist and album."""
        try:
            tags = mutagen.File(file, easy=True)
        except mutagen.MutagenError:
            return None
        read = {key: str(values[0]).strip() for key, values in dict(tags or {}).items() if values}
        if not all(read.get(key) for key in ("title", "artist", "album")):
            return None
        return FoundSong(
            title=read["title"],
            artist=read["artist"],
            album=read["album"],
            source=str(file),
            year=self._number(read.get("originaldate") or read.get("date")),
            genre=read.get("genre") or None,
            track=self._number(read.get("tracknumber")),
            cover=self._cover(file),
            is_compilation=read.get("compilation", "") not in self._NOT_A_COMPILATION,
        )

    def _cover(self, file: Path) -> Cover | None:
        """Return the picture beside a file, or the one in it."""
        for name in self._COVER_NAMES:
            for suffix, kind in self._PICTURES.items():
                if (beside := file.with_name(name + suffix)).is_file():
                    return Cover(beside.read_bytes(), kind)
        try:
            if file.suffix.lower() == ".flac":
                pictures = [(picture.data, picture.mime) for picture in FLAC(file).pictures]
            elif file.suffix.lower() == ".mp3":
                pictures = [(frame.data, frame.mime) for frame in ID3(file).getall("APIC")]
            else:
                pictures = []
        except mutagen.MutagenError:
            return None
        return next((Cover(data, ".png" if "png" in mime else ".jpg") for data, mime in pictures), None)

    @staticmethod
    def _number(text: str | None) -> int | None:
        """Return the number a tag starts with, such as the year of a date or the track of `3/12`."""
        digits = (text or "").split("-")[0].split("/")[0]
        return int(digits) if digits.isdigit() and int(digits) else None
