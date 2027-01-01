import pytest

from yarg_pipeline.magma.genre import Genre


@pytest.mark.parametrize(
    ("text", "name"),
    [
        ("Alternative", "alternative"),
        ("New Wave", "new_wave"),
        ("Hip-Hop", "hiphoprap"),
        ("Southern Rock", "southernrock"),
        ("Progressive Metal", "metal"),
        ("Alternative Rock", "alternative"),
        ("Zydeco", "other"),
        ("???", "other"),
    ],
)
def test_a_genre_is_matched_to_the_closest_magma_knows(text, name):
    assert Genre.closest_to(text).name == name
