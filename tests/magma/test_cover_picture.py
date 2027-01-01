import pytest
from PIL import Image

from yarg_pipeline.errors import PipelineError
from yarg_pipeline.magma.cover_picture import CoverPicture


def test_a_cover_becomes_a_bitmap_and_a_texture(tmp_path):
    Image.new("RGB", (500, 400), (255, 0, 0)).save(tmp_path / "cover.png")
    cover = CoverPicture(tmp_path / "cover.png")
    cover.write_bitmap(tmp_path / "cover.bmp")
    with Image.open(tmp_path / "cover.bmp") as bitmap:
        assert (bitmap.size, bitmap.mode) == ((256, 256), "RGB")
    texture = cover.texture()
    assert len(texture) == 32 + sum(size * size // 2 for size in (256, 128, 64, 32, 16))
    assert texture[:13] == bytes.fromhex("01 04 08000000 04 0001 0001 8000")
    # Pure red, which is F800 in a compressed picture, with its bytes the Xbox's way round.
    assert texture[32:34] == bytes.fromhex("f800")


def test_a_file_that_is_not_a_picture_is_refused(tmp_path):
    (tmp_path / "cover.jpg").write_text("words", "utf-8")
    with pytest.raises(PipelineError, match="not a usable picture"):
        CoverPicture(tmp_path / "cover.jpg")
