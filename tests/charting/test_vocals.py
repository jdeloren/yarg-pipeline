import numpy as np
import pytest
import soundfile as sf

from yarg_pipeline.charting.profile import VocalsProfile
from yarg_pipeline.charting.vocals import Vocals
from yarg_pipeline.errors import PipelineError
from yarg_pipeline.lyrics.lyric_aligner import SungSyllable

RATE = 22050


def sing(tmp_path, *passages):
    """Write a voice holding each pitch for a time, or resting where there is none."""
    sound = []
    for pitch, length_s in passages:
        phase = 2 * np.pi * 440 * 2 ** (((pitch or 0) - 69) / 12) * np.arange(int(RATE * length_s)) / RATE
        voice = 0.1 * sum(np.sin(harmonic * phase) / harmonic for harmonic in range(1, 8))
        sound.append(voice if pitch else np.zeros(len(phase)))
    sf.write(tmp_path / "v.wav", np.concatenate(sound), RATE)
    return tmp_path / "v.wav"


def syllable(text, start_s, line=0):
    return SungSyllable(text=text, line=line, start_s=start_s, end_s=start_s + 0.05, sureness=1)


def test_each_syllable_is_a_note_held_until_the_voice_stops(tmp_path):
    stem = sing(tmp_path, (None, 0.5), (57, 0.5), (60, 1), (None, 1))
    first, second = Vocals(stem, [syllable("o-", 0.5), syllable("ver", 1)], VocalsProfile()).listen().sung
    assert (first.pitch, first.text, second.pitch, second.text) == (57, "o-", 60, "ver")
    assert first.end_s == 1
    assert second.end_s == pytest.approx(2, abs=0.06)


def test_a_slide_is_a_note_of_its_own_unless_the_profile_wants_longer(tmp_path):
    stem = sing(tmp_path, (57, 0.5), (60, 0.5), (None, 0.5))
    sung = Vocals(stem, [syllable("oh", 0)], VocalsProfile()).listen().sung
    assert [(note.pitch, note.text) for note in sung] == [(57, "oh"), (60, "+")]
    assert sung[1].start_s == pytest.approx(0.5, abs=0.06)
    assert len(Vocals(stem, [syllable("oh", 0)], VocalsProfile(min_slide_s=0.8)).listen()) == 1


def test_a_lone_note_an_octave_out_is_moved_back_but_a_high_passage_stays(tmp_path):
    low, high = [(57, 0.3), (69, 0.3)] + [(57, 0.3)] * 6, [(69, 0.3)] * 8
    stem = sing(tmp_path, *low, *high)
    words = [syllable("la", 0.3 * index) for index in range(16)]
    assert [note.pitch for note in Vocals(stem, words, VocalsProfile()).listen().sung] == [57] * 8 + [69] * 8


def test_a_whispered_syllable_keeps_the_last_pitch_and_no_words_is_an_error(tmp_path):
    stem = sing(tmp_path, (57, 0.5), (None, 1))
    sung = Vocals(stem, [syllable("la", 0), syllable("sh", 1)], VocalsProfile()).listen().sung
    assert [note.pitch for note in sung] == [57, 57]
    with pytest.raises(PipelineError, match="no words"):
        Vocals(stem, [], VocalsProfile()).listen()
