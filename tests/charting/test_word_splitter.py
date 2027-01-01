import pytest

from yarg_pipeline.charting.word_splitter import WordSplitter


@pytest.mark.parametrize(
    ("word", "count", "pieces"),
    [
        ("fly", 1, ["fly"]),
        ("fly", 2, ["fl-", "y"]),
        ("small", 3, ["sma-", "ll", "+"]),
        ("world", 2, ["wor-", "ld"]),
        ("world", 3, ["wo-", "r-", "ld"]),
        ("stars", 4, ["sta-", "r-", "s", "+"]),
        ("yeah", 2, ["ye-", "ah"]),
        ("eyes", 2, ["eye-", "s"]),
        ("I", 2, ["I", "+"]),
    ],
)
def test_each_note_of_a_word_has_a_piece(word, count, pieces):
    assert WordSplitter().pieces(word, count) == pieces
