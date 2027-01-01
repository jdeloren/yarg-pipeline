import pytest

from yarg_pipeline.errors import PipelineError
from yarg_pipeline.magma.song_listing import SongListing
from yarg_pipeline.yarg.song_details import Difficulty, SongDetails

DETAILS = SongDetails(
    title='Say "Hi"',
    artist="A & B",
    album="C",
    year=2009,
    genre="Alternative Rock",
    charter="D",
    rating="family friendly",
    difficulty=Difficulty(guitar=2, drums=4, vocals=3, band=3),
)
PARTS = ("PART GUITAR", "PART DRUMS", "PART VOCALS")


def test_what_magma_leaves_blank_is_filled_in(magma_listing):
    text = SongListing(DETAILS, PARTS).finish(magma_listing, "sayhi", turn_up_db=6)
    assert text.startswith("(\n   'sayhi'")
    assert '"songs/sayhi/sayhi"' in text
    assert "('hopo_threshold' 170)" in text
    assert "'vols' (6.00 6.00 6.00 6.00)" in text
    assert "('rating' 1)" in text
    assert "('song_id' 'sayhi') ('author' \"D\")" in text
    for rank in ("('guitar' 198)", "('drum' 293)", "('vocals' 250)", "('band' 255)", "('bass' 0)", "('keys' 0)"):
        assert rank in text
    assert "(4 5)" in text
    assert text.count("(") == text.count(")")


def test_a_song_without_a_rating_says_so(magma_listing):
    details = DETAILS.model_copy(update={"rating": None})
    assert "('rating' 4)" in SongListing(details, PARTS).finish(magma_listing, "sayhi", turn_up_db=6)


def test_an_unknown_kind_of_listing_is_refused():
    with pytest.raises(PipelineError, match="not as expected"):
        SongListing(DETAILS, PARTS).finish("(\n 'song'\n)", "sayhi", turn_up_db=6)
