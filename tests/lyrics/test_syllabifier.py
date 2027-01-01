import pytest

from yarg_pipeline.lyrics.syllabifier import Syllabifier


@pytest.mark.parametrize(
    ("word", "syllables"),
    [
        ("stone", ["stone"]),
        ("fingertips", ["fin-", "ger-", "tips"]),
        ("walkin'", ["walk-", "in'"]),
        ("fi-re", ["fi-", "re"]),
    ],
)
def test_a_word_is_split_by_the_dictionary_and_by_its_own_hyphens(word, syllables):
    assert Syllabifier().split(word) == syllables
