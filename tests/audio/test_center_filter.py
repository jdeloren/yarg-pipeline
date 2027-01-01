import numpy as np
import pytest
import soundfile as sf

from yarg_pipeline.audio.center_filter import CenterFilter
from yarg_pipeline.errors import PipelineError

RATE = 22050


def test_what_is_in_the_middle_is_kept_and_the_sides_are_not(tmp_path):
    seconds = np.arange(2 * RATE) / RATE
    lead, side = (0.3 * np.sin(2 * np.pi * pitch * seconds) for pitch in (880, 330))
    sf.write(tmp_path / "guitar.wav", np.stack([lead + side, lead - side], axis=1), RATE)
    CenterFilter(tmp_path / "guitar.wav").write(tmp_path / "lead.wav")
    kept, _ = sf.read(tmp_path / "lead.wav")
    assert len(kept) == len(seconds)
    assert kept[RATE // 2 : -RATE // 2] == pytest.approx(lead[RATE // 2 : -RATE // 2], abs=0.02)
    with pytest.raises(PipelineError, match="already exists"):
        CenterFilter(tmp_path / "guitar.wav").write(tmp_path / "lead.wav")


def test_a_mono_stem_has_no_middle(tmp_path):
    sf.write(tmp_path / "guitar.wav", np.zeros(RATE), RATE)
    with pytest.raises(PipelineError, match="not stereo"):
        CenterFilter(tmp_path / "guitar.wav").write(tmp_path / "lead.wav")
