import pytest

from yarg_pipeline.charting.vocal_part import SungNote
from yarg_pipeline.charting.word_fitter import WordFitter


def fitted(*notes, split=True):
    """Fit notes given as a start, a pitch and a text, each lasting until the next, and return them so."""
    starts = [start_s for start_s, _, _ in notes]
    sung = [
        SungNote(start_s, end_s, pitch, text, 0)
        for (start_s, pitch, text), end_s in zip(notes, [*starts[1:], starts[-1] + 1], strict=True)
    ]
    return [(note.start_s, note.pitch, note.text) for note in WordFitter(0.06, split).fitted(sung)]


def test_a_part_too_brief_to_sing_lasts_until_the_note_changes():
    notes = [(0, 52, "e-"), (0.02, 52, "nough"), (0.3, 57, "+"), (1, 59, "We're")]
    assert fitted(*notes) == [(0, 52, "e-"), (0.3, 57, "nough"), (1, 59, "We're")]


def test_a_part_too_brief_to_sing_joins_the_next_if_the_note_does_not_change():
    assert fitted((0, 62, "a-"), (0.04, 62, "ny-"), (0.3, 59, "thing")) == [(0, 62, "any-"), (0.3, 59, "thing")]


@pytest.mark.parametrize(("split", "texts"), [(True, ["fl-", "y"]), (False, ["fly", "+"])])
def test_a_word_is_split_at_its_note_change_if_wanted(split, texts):
    assert [text for *_, text in fitted((0, 61, "fly"), (0.5, 62, "+"), split=split)] == texts


def test_a_part_starts_where_the_note_changes_to_its_own():
    assert fitted((0, 64, "geth-"), (0.3, 57, "+"), (0.5, 57, "er")) == [(0, 64, "geth-"), (0.3, 57, "er")]
    assert fitted((0, 64, "geth-"), (0.3, 59, "+"), (0.5, 57, "er"))[1:] == [(0.3, 59, "+"), (0.5, 57, "er")]
