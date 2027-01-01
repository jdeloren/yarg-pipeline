from yarg_pipeline.charting.quick_runs import QuickRuns
from yarg_pipeline.transcription.chord import Chord
from yarg_pipeline.transcription.strum import Strum

C, G = Chord(48, (4, 7)), Chord(43, (7,))


def played(*strums):
    """Return what is left of strums given as a beat and a chord, at ten beats a minute less than two a second."""
    made = [Strum(beat * 0.65, beat * 0.65 + 0.1, (chord.root if chord else 60,), 0.5, chord) for beat, chord in strums]
    return [(round(s.start_s / 0.65, 2), s.chord) for s in QuickRuns(0.15).playable(made, [beat for beat, _ in strums])]


def test_a_chord_changes_on_the_beat_and_the_strum_before_it_gives_way():
    assert played((0.5, C), (0.67, C), (0.83, C), (1, G)) == [(0.5, C), (0.67, C), (1, G)]


def test_within_a_quick_run_off_the_beat_the_chord_stays():
    assert played((0.5, C), (0.67, G), (1, G)) == [(0.5, C), (0.67, C), (1, G)]


def test_slower_changes_and_single_notes_are_left_alone():
    steady = [(0, C), (0.33, G), (0.67, C), (0.83, None), (1, G)]
    assert played(*steady) == steady
