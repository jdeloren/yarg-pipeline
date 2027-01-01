from pathlib import Path

import pytest

from yarg_pipeline.config import load
from yarg_pipeline.errors import PipelineError

EXAMPLE = Path(__file__).parents[1] / "yarg-pipeline.example.toml"


def test_the_example_settings_load():
    assert load(EXAMPLE).models["kit"].starts_from == "drums"


def test_missing_or_misspelled_settings_are_refused(tmp_path):
    with pytest.raises(PipelineError, match="Copy yarg-pipeline"):
        load(tmp_path / "none.toml")
    wrong = tmp_path / "wrong.toml"
    wrong.write_text(EXAMPLE.read_text(encoding="utf-8").replace("[reaper]", "[reeper]"), encoding="utf-8")
    with pytest.raises(PipelineError, match="reeper"):
        load(wrong)
