from pathlib import Path

import pytest

from yarg_pipeline.charting.profile import ChartProfile, load_profile
from yarg_pipeline.errors import PipelineError


def test_no_file_means_the_default_profile():
    assert load_profile(None) == ChartProfile()


def test_a_profile_changes_only_what_it_names(tmp_path):
    path = tmp_path / "p.toml"
    path.write_text('[drums.sensitivity]\nkick = 0.6\n[drums.cymbal_lanes]\nride = "green"\n')
    drums, default = load_profile(path).drums, ChartProfile().drums
    assert drums.sensitivity == {**default.sensitivity, "kick": 0.6}
    assert drums.cymbal_lanes == {**default.cymbal_lanes, "ride": "green"}
    assert drums.grid_divisions == default.grid_divisions


@pytest.mark.parametrize("text", ["[drums.sensitivity]\ncowbell = 0.5\n", "[drums]\ngrid_divisions = [0]\n", "[drums"])
def test_a_mistake_in_a_profile_is_refused(tmp_path, text):
    path = tmp_path / "p.toml"
    path.write_text(text)
    with pytest.raises(PipelineError, match="not a usable profile"):
        load_profile(path)


def test_the_written_default_matches_the_real_one():
    assert load_profile(Path(__file__).parents[2] / "profiles" / "default.toml") == ChartProfile()
