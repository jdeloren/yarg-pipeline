import pytest

from yarg_pipeline.errors import PipelineError
from yarg_pipeline.lyrics.lyric_sheet import LyricSheet


def test_timed_lines_keep_their_times_and_lose_what_is_not_sung_by_the_lead():
    sheet = LyricSheet.parse("[ar:Someone]\n[00:12.50] One, two (ooh)\n[01:02.00]\n[01:05.25] don’t - stop!\n")  # noqa: RUF001
    assert [(line.words, line.start_s) for line in sheet.lines] == [(("One", "two"), 12.5), (("don't", "stop!"), 65.25)]
    assert sheet.is_timed


def test_plain_or_disordered_lines_are_not_timed():
    assert not LyricSheet.parse("one two\n\nthree").is_timed
    assert not LyricSheet.parse("[00:09.00] one\n[00:02.00] two").is_timed


def test_times_can_be_dropped():
    assert [line.start_s for line in LyricSheet.parse("[00:09.00] one").untimed().lines] == [None]


def test_a_missing_or_wordless_file_is_reported(tmp_path):
    with pytest.raises(PipelineError, match="not a readable"):
        LyricSheet.read(tmp_path / "none.txt")
    (tmp_path / "empty.txt").write_text("[00:01.00]\n")
    with pytest.raises(PipelineError, match="no words"):
        LyricSheet.read(tmp_path / "empty.txt")
