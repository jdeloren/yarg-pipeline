"""Turns an album cover into the forms Magma and the game take."""

import io
from pathlib import Path

import numpy as np
from PIL import Image, UnidentifiedImageError

from yarg_pipeline.errors import PipelineError


class CoverPicture:
    """An album cover, made square at the game's size."""

    _SIZE = 256
    _SMALLER_COPIES = 4
    _BITS_PER_PIXEL = 4
    _COMPRESSION = "DXT1"
    _COMPRESSION_NUMBER = 8
    _DDS_HEADER_BYTES = 128
    _HEADER_BYTES = 32

    def __init__(self, file: Path) -> None:
        """Read a picture."""
        try:
            with Image.open(file) as picture:
                self._picture = picture.convert("RGB").resize((self._SIZE, self._SIZE), Image.Resampling.LANCZOS)
        except (OSError, UnidentifiedImageError) as error:
            raise PipelineError(f"{file} is not a usable picture: {error}") from error

    def write_bitmap(self, target: Path) -> None:
        """Write the picture as Magma takes it."""
        self._picture.save(target, "BMP")

    def texture(self) -> bytes:
        """Return the picture as the game draws it, followed by smaller and smaller copies."""
        numbers = (
            (1, 1),
            (self._BITS_PER_PIXEL, 1),
            (self._COMPRESSION_NUMBER, 4),
            (self._SMALLER_COPIES, 1),
            (self._SIZE, 2),
            (self._SIZE, 2),
            (self._SIZE * self._BITS_PER_PIXEL // 8, 2),
        )
        header = b"".join(number.to_bytes(length, "little") for number, length in numbers)
        sizes = [self._SIZE >> halvings for halvings in range(self._SMALLER_COPIES + 1)]
        return header.ljust(self._HEADER_BYTES, b"\0") + b"".join(self._compressed(size) for size in sizes)

    def _compressed(self, size: int) -> bytes:
        """Return the picture at a size, compressed, with each pair of bytes swapped as the Xbox reads them."""
        file = io.BytesIO()
        picture = self._picture.resize((size, size), Image.Resampling.LANCZOS)
        picture.save(file, "DDS", pixel_format=self._COMPRESSION)
        return np.frombuffer(file.getvalue()[self._DDS_HEADER_BYTES :], dtype="<u2").byteswap().tobytes()
