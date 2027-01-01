import pytest

from yarg_pipeline.transcription.chord import Chord
from yarg_pipeline.transcription.chord_finder import ChordFinder
from yarg_pipeline.transcription.notes import PlayedNote
from yarg_pipeline.transcription.strum import Strum

STRUM_S = 0.25
# Two frets on a neck, with an open D ringing through: D, C# and E at the bottom.
D, A, E = (50, 66), (49, 64), (52, 67)
OPEN_D = 50


def played(chords, *, misheard=()):
    strums, notes = [], []
    for index, pitches in enumerate(chords):
        start_s = index * STRUM_S
        heard = pitches[:1] if index in misheard else pitches
        strums.append(Strum(start_s, start_s + STRUM_S, heard, 0.9))
        notes += [PlayedNote(start_s=start_s, end_s=start_s + STRUM_S, pitch=p, strength=0.8) for p in heard]
        notes.append(PlayedNote(start_s=start_s, end_s=start_s + STRUM_S, pitch=OPEN_D, strength=0.2))
    return strums, notes


def roots(strums):
    return [strum.chord.root if strum.chord else None for strum in strums]


def test_a_returning_chord_is_the_same_chord_though_a_strum_is_misheard():
    strums, notes = played([*[D] * 6, *[A] * 6, *[E] * 6, *[D] * 6], misheard={2, 9})
    found = ChordFinder().labelled(strums, notes)
    assert roots(found) == [50] * 6 + [49] * 6 + [52] * 6 + [50] * 6
    assert found[0].chord is not None
    assert found[0].chord == found[-1].chord == Chord(50, (16,))


def test_a_single_note_riff_has_no_chords():
    strums, notes = played([(45,), (48,), (45,), (50,), (45,), (48,)] * 3)
    assert roots(ChordFinder().labelled(strums, notes)) == [None] * 18
    assert ChordFinder().labelled([], []) == []


@pytest.mark.parametrize(("chord_share", "is_chord"), [(0.3, True), (0.8, False)])
def test_how_much_must_be_struck_together_is_a_choice(chord_share, is_chord):
    strums, notes = played([D] * 10, misheard={1, 3, 5, 7})
    found = ChordFinder(chord_share=chord_share).labelled(strums, notes)
    assert all((strum.chord is not None) is is_chord for strum in found)
