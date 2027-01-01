import numpy as np
import pytest
import soundfile as sf

from yarg_pipeline.transcription.bass_listener import BassListener

RATE = 44100
E1, G1, D2, G2 = 28, 31, 38, 43


@pytest.fixture
def play(tmp_path):
    """Write plucked bass notes, each a pitch, when it starts and how loud it is, cutting off the one before."""

    def write(*notes, length_s):
        audio = np.zeros(int(RATE * length_s))
        for (pitch, start_s, loudness), end_s in zip(notes, [*(note[1] for note in notes[1:]), length_s], strict=True):
            time_s = np.arange(int(RATE * (end_s - start_s))) / RATE
            hz = 440 * 2 ** ((pitch - 69) / 12)
            string = sum(np.sin(2 * np.pi * hz * times * time_s) / times for times in range(1, 9))
            audio[int(start_s * RATE) :][: len(time_s)] = 0.2 * loudness * string * np.exp(-2 * time_s)
        sf.write(tmp_path / "bass.wav", audio, RATE)
        return BassListener(tmp_path / "bass.wav", min_stroke_db=2.5, fastest_picking_s=0.11).listen()

    return write


def test_a_riff_is_heard_down_to_the_lowest_string(play):
    heard = play((E1, 0.5, 1), (G1, 1, 1), (D2, 1.5, 1), (G2, 2, 1), length_s=3)
    assert [note.pitches for note in heard] == [(E1,), (G1,), (D2,), (G2,)]
    assert [note.start_s for note in heard] == pytest.approx([0.5, 1, 1.5, 2], abs=0.04)


def test_the_same_note_struck_again_counts_but_ringing_on_does_not(play):
    heard = play((G1, 0.5, 1), (G1, 1.5, 1), length_s=3)
    assert [note.start_s for note in heard] == pytest.approx([0.5, 1.5], abs=0.04)


def test_silence_has_no_notes(play):
    assert play((G1, 0.5, 0), length_s=1) == []


def test_a_new_pitch_is_a_new_note_even_when_it_is_softer(play):
    heard = play((G2, 0.5, 1), (D2, 1, 0.3), length_s=2)
    assert [note.pitches for note in heard] == [(G2,), (D2,)]
    assert heard[1].start_s == pytest.approx(1, abs=0.04)


def test_a_rumble_without_overtones_is_not_a_note(tmp_path):
    time_s = np.arange(RATE * 3) / RATE
    string = sum(np.sin(2 * np.pi * 98 * times * time_s) / times for times in range(1, 9))
    rumble = np.sin(2 * np.pi * 45 * time_s) * np.clip(time_s - 1.5, 0, 1)
    sf.write(tmp_path / "bass.wav", 0.1 * string * (time_s > 0.5) * (time_s < 1.3) + 0.5 * rumble, RATE)
    heard = BassListener(tmp_path / "bass.wav", min_stroke_db=2.5, fastest_picking_s=0.11).listen()
    assert [note.pitches for note in heard] == [(G2,)]


def test_a_soft_repeat_of_a_ringing_note_is_heard(play):
    heard = play((G1, 0.5, 1), (G1, 1, 0.8), (G1, 1.5, 0.7), length_s=2)
    assert [note.start_s for note in heard] == pytest.approx([0.5, 1, 1.5], abs=0.04)


def test_overtones_that_flicker_while_a_note_rings_are_not_a_repeat(tmp_path):
    time_s = np.arange(RATE * 2) / RATE
    body = np.sin(2 * np.pi * 98 * time_s) + 0.5 * np.sin(2 * np.pi * 196 * time_s)
    overtones = sum(np.sin(2 * np.pi * 98 * times * time_s) for times in range(4, 9))
    flicker = np.where(time_s > 1.2, 0.03, 0.01) * overtones
    sf.write(tmp_path / "bass.wav", 0.2 * (body + flicker) * (time_s > 0.5), RATE)
    heard = BassListener(tmp_path / "bass.wav", min_stroke_db=2.5, fastest_picking_s=0.11).listen()
    assert [note.pitches for note in heard] == [(G2,)]


def test_a_note_struck_over_a_rumble_is_kept(tmp_path):
    time_s = np.arange(RATE * 2) / RATE
    string = sum(np.sin(2 * np.pi * 98 * times * time_s) / times for times in range(1, 9))
    rumble = np.sin(2 * np.pi * 35 * time_s) * np.clip(time_s - 0.3, 0, 1)
    sf.write(tmp_path / "bass.wav", 0.05 * string * (time_s > 1) + 0.1 * rumble, RATE)
    heard = BassListener(tmp_path / "bass.wav", min_stroke_db=2.5, fastest_picking_s=0.11).listen()
    assert [note.pitches for note in heard] == [(G2,)]
    assert heard[0].start_s == pytest.approx(1, abs=0.04)


def test_the_pitch_is_the_one_a_note_starts_on_not_the_one_it_sags_to(tmp_path):
    time_s = np.arange(RATE) / RATE
    hz = 98 * 2 ** (-np.clip(time_s - 0.65, 0, 0.1) * 10 * 3 / 12)
    phase = 2 * np.pi * np.cumsum(hz) / RATE
    string = sum(np.sin(phase * times) / times for times in range(1, 9))
    sf.write(tmp_path / "bass.wav", 0.1 * string * (time_s > 0.5) * (time_s < 0.8), RATE)
    heard = BassListener(tmp_path / "bass.wav", min_stroke_db=2.5, fastest_picking_s=0.11).listen()
    assert heard[0].pitches == (G2,)


def test_a_faint_tail_before_a_stroke_does_not_start_the_note_early(play):
    heard = play((D2, 0.3, 1), (G1, 0.8, 0.03), (G1, 1.1, 1), length_s=2)
    assert [note.start_s for note in heard] == pytest.approx([0.3, 1.1], abs=0.04)


def test_a_noise_as_a_note_is_let_go_is_not_a_repeat(tmp_path):
    time_s = np.arange(RATE * 2) / RATE
    string = sum(np.sin(2 * np.pi * 98 * times * time_s) / times for times in range(1, 9))
    loudness = np.select([time_s < 0.5, time_s < 0.75, time_s < 0.81], [0, 1, 1.6], 0)
    later = (time_s > 1) * 1.0
    sf.write(tmp_path / "bass.wav", 0.1 * string * (loudness + later), RATE)
    heard = BassListener(tmp_path / "bass.wav", min_stroke_db=2.5, fastest_picking_s=0.11).listen()
    assert [note.start_s for note in heard] == pytest.approx([0.5, 1], abs=0.04)
