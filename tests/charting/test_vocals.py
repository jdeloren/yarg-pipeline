import numpy as np
import pytest
import soundfile as sf

from yarg_pipeline.charting.profile import VocalsProfile
from yarg_pipeline.charting.vocals import Vocals
from yarg_pipeline.errors import PipelineError
from yarg_pipeline.lyrics.lyric_aligner import SungSyllable

RATE = 22050


def sing(tmp_path, *passages, loudness=()):
    """Write a voice holding each pitch for a time, or resting where there is none. Each can have a loudness."""
    sound = []
    for pitch, length_s in passages:
        phase = 2 * np.pi * 440 * 2 ** (((pitch or 0) - 69) / 12) * np.arange(int(RATE * length_s)) / RATE
        voice = 0.1 * sum(np.sin(harmonic * phase) / harmonic for harmonic in range(1, 8))
        loud = loudness[len(sound)] if loudness else 1
        sound.append(loud * voice if pitch else np.zeros(len(phase)))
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
    assert [(note.pitch, note.text) for note in sung] == [(57, "o-"), (60, "h")]
    marked = Vocals(stem, [syllable("oh", 0)], VocalsProfile(split_at_note_changes=False)).listen().sung
    assert [note.text for note in marked] == ["oh", "+"]
    assert sung[1].start_s == pytest.approx(0.5, abs=0.06)
    assert len(Vocals(stem, [syllable("oh", 0)], VocalsProfile(min_slide_time=0.8)).listen()) == 1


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


def test_a_word_heard_late_starts_where_the_voice_came_back(tmp_path):
    stem = sing(tmp_path, (57, 0.5), (None, 0.3), (60, 1.2))
    _, late = Vocals(stem, [syllable("kids", 0), syllable("are", 1.5)], VocalsProfile()).listen().sung
    assert late.start_s == pytest.approx(0.8, abs=0.03)


@pytest.mark.parametrize(("word", "start_s"), [("old", 1), ("told", 1.8)])
def test_a_long_vowel_with_no_break_before_it_starts_where_the_pitch_moves(tmp_path, word, start_s):
    stem = sing(tmp_path, (52, 1), (55, 1.2))
    sung = Vocals(stem, [syllable("are", 0), syllable(word, 1.8)], VocalsProfile()).listen().sung
    assert next(note.start_s for note in sung if note.text == word) == pytest.approx(start_s, abs=0.06)


def test_a_note_is_held_while_the_voice_fades(tmp_path):
    stem = sing(tmp_path, (57, 1), (57, 0.5), (57, 0.5), (None, 1), loudness=(1, 0.4, 0.15, 1))
    assert Vocals(stem, [syllable("ki-", 0)], VocalsProfile()).listen().end_s == pytest.approx(2, abs=0.06)


def test_the_last_consonants_of_a_held_word_are_brief(tmp_path):
    stem = sing(tmp_path, (57, 2), (None, 1))
    tail = SungSyllable(text="ds", line=0, start_s=1, end_s=2, sureness=1)
    held, brief = Vocals(stem, [syllable("ki-", 0), tail], VocalsProfile()).listen().sung
    assert held.end_s == brief.start_s == pytest.approx(1.85, abs=0.01)


def test_a_scrap_of_pitch_is_not_believed(tmp_path):
    stem = sing(tmp_path, (57, 1), (None, 0.5), (45, 0.06), (None, 1))
    last = SungSyllable(text="sh", line=0, start_s=1.5, end_s=2.4, sureness=1)
    words = [syllable("la", 0), last]
    assert len(Vocals(stem, words, VocalsProfile()).listen()) == 2


def test_part_of_a_longer_word_is_not_split_again(tmp_path):
    stem = sing(tmp_path, (57, 0.5), (60, 0.5), (57, 0.5), (60, 0.5))
    sung = Vocals(stem, [syllable("ba-", 0), syllable("by", 1)], VocalsProfile()).listen().sung
    assert [note.text for note in sung] == ["ba-", "+", "by", "+"]


def test_a_short_break_he_sings_is_kept_and_an_unclear_pitch_is_not_a_break(tmp_path):
    rate, hoarse = 22050, np.random.default_rng(1).normal(size=22050) * 0.1
    sf.write(tmp_path / "v.wav", np.concatenate([hoarse, np.zeros(rate // 8), hoarse]), rate)
    first, second = (
        Vocals(tmp_path / "v.wav", [syllable("we", 0), syllable("can", 1.125)], VocalsProfile()).listen().sung
    )
    assert first.end_s == pytest.approx(1, abs=0.03)
    assert second.end_s == pytest.approx(2.125, abs=0.03)


def test_a_word_hardly_heard_is_sung_where_the_voice_comes_in_before_the_next(tmp_path):
    stem = sing(tmp_path, (57, 1), (None, 0.3), (60, 0.1), (None, 0.1), (60, 0.5))
    unsure = SungSyllable(text="we", line=0, start_s=0.6, end_s=0.8, sureness=0.02)
    sung = Vocals(stem, [syllable("yes", 0), unsure, syllable("can", 1.5)], VocalsProfile()).listen().sung
    assert sung[1].start_s == pytest.approx(1.3, abs=0.03)
    assert sung[0].end_s == pytest.approx(1, abs=0.03)
