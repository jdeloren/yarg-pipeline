from collections.abc import Iterator
from pathlib import Path

import pytest

from yarg_pipeline.charting.attacks import Attacks
from yarg_pipeline.charting.profile import ChartProfile, Choices, Gate, GuitarProfile, Section, load_profile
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


def settings(choices: type[Choices]) -> Iterator[str]:
    """Yield the name of every setting in a group, and in the groups within it."""
    for name, field in choices.model_fields.items():
        if isinstance(field.annotation, type) and issubclass(field.annotation, Choices):
            yield from settings(field.annotation)
        else:
            yield name


def test_every_setting_is_explained_in_the_guide():
    guide = (Path(__file__).parents[2] / "docs" / "CHARTING.md").read_text(encoding="utf-8")
    names = {name for group in (ChartProfile, Section, Gate) for name in settings(group)}
    assert not [name for name in sorted(names) if f"`{name}`" not in guide]


def test_quick_strokes_get_places_between_the_usual_ones():
    usual = GuitarProfile(grid_divisions=(3,))
    assert usual.for_attacks() == usual
    enough, quick = (usual.model_copy(update={"attacks": x}).for_attacks() for x in (Attacks.ENOUGH, Attacks.QUICK))
    assert (enough.grid_divisions, quick.grid_divisions) == ((3,), (3, 6))
    assert enough.fastest_picking == quick.fastest_picking < usual.fastest_picking


def test_a_misspelled_setting_is_refused_with_the_right_name(tmp_path):
    (tmp_path / "old.toml").write_text("[bass]\nmin_stroke_db = 2", encoding="utf-8")
    with pytest.raises(PipelineError, match=r"min_stroke_db is not a setting here; did you mean min_stroke\?"):
        load_profile(tmp_path / "old.toml")
