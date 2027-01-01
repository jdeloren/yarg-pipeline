from yarg_pipeline.transcription.brush_filter import BrushFilter
from yarg_pipeline.transcription.notes import PlayedNote
from yarg_pipeline.transcription.strum import Strum

CHORD = (43, 47, 50)


def played(*strokes):
    """Make strums from (time, pitches, strength, length)."""
    strums = [Strum(start_s, start_s + length_s, pitches, strength) for start_s, pitches, strength, length_s in strokes]
    notes = [
        PlayedNote(start_s=start_s, end_s=start_s + length_s, pitch=pitch, strength=strength)
        for start_s, pitches, strength, length_s in strokes
        for pitch in pitches
    ]
    return strums, notes


def passed_times(strokes, *, min_share=0.7):
    brushes = BrushFilter(min_share=min_share, chord_share=0.3, same_stroke_s=0.11)
    return [strum.start_s for strum in brushes.passed(*played(*strokes))]


def test_a_string_brushed_between_chords_is_left_out_unless_all_are_wanted():
    chords = [(beat * 0.9, CHORD, 0.7, 0.3) for beat in range(6)]
    brushes = [(beat * 0.9 + 0.3, (50,), 0.5, 0.2) for beat in (0, 2, 3)]
    assert passed_times([*chords, *brushes]) == [start_s for start_s, *_ in chords]
    assert len(passed_times([*chords, *brushes], min_share=0)) == 9


def test_a_softer_strum_that_changes_the_chord_is_kept():
    strokes = [(beat * 0.9, CHORD, 0.9, 0.3) for beat in range(6)]
    assert 2.2 in passed_times([*strokes, (2.2, (54, 57), 0.5, 0.25)])
    assert 2.2 not in passed_times([*strokes, (2.2, CHORD[:2], 0.5, 0.1)])


def test_steady_strumming_keeps_its_light_strokes():
    strokes = [(index * 0.2, CHORD, 0.4 if index % 2 else 0.9, 0.2) for index in range(60)]
    assert len(passed_times(strokes)) == 60


def test_a_riff_keeps_its_quiet_notes_and_overtones_are_not_chords():
    riff = [(index * 0.3 + (0.3 if index > 3 else 0), (45, 57), 0.3 if index % 3 else 0.9, 0.2) for index in range(12)]
    strums, heard = played(*riff)
    notes = [note.model_copy(update={"strength": note.strength * 0.8}) if note.pitch == 57 else note for note in heard]
    brushes = BrushFilter(min_share=0.7, chord_share=0.3, same_stroke_s=0.11)
    assert len(brushes.passed(strums, notes)) == 12


def test_two_strums_within_one_stroke_are_the_stronger():
    assert passed_times([(1.0, CHORD, 0.5, 0.3), (1.05, CHORD, 0.9, 0.3)]) == [1.05]
    assert passed_times([]) == []


def test_a_short_picked_run_is_not_steady_strumming():
    chords = [(beat * 0.9, CHORD, 0.9, 0.3) for beat in range(20)]
    run = [(7.2 + index * 0.2, (50,), 0.4, 0.15) for index in range(1, 12) if index % 9 not in (0, 4)]
    times = passed_times([*chords, *run])
    assert times == [start_s for start_s, *_ in chords]
