from pathlib import Path

import pytest

from yarg_pipeline.config import SeparationModel
from yarg_pipeline.errors import PipelineError
from yarg_pipeline.separation.stem_splitter import StemSplitter


def model(makes, starts_from="song"):
    return SeparationModel(
        models_dir=Path("m"), method="mdx", model="x", makes=tuple(makes.split()), starts_from=starts_from
    )


MODELS = {
    "guitar": model("guitar"),
    "song": model("drums bass guitar other"),
    "kit": model("kick snare", starts_from="drums"),
}


class FakeUvr:
    """Writes, for each stem, which model made it from which file."""

    def __init__(self):
        self.runs = []

    def separate(self, chosen, audio, out):
        self.runs.append(audio.stem)
        out.mkdir()
        for stem in chosen.makes:
            (out / f"{stem}.wav").write_text(f"{out.name} from {audio.stem}", encoding="utf-8")
        return {stem: out / f"{stem}.wav" for stem in chosen.makes}


@pytest.fixture
def song(tmp_path):
    path = tmp_path / "track.flac"
    path.touch()
    return path


def test_only_the_stems_asked_for_are_kept_each_from_its_preferred_model(song, tmp_path):
    uvr, out = FakeUvr(), tmp_path / "out"
    made = StemSplitter(uvr, MODELS).split(song, out, ["bass", "guitar", "snare"], source="song")
    assert {stem: path.read_text(encoding="utf-8") for stem, path in made.items()} == {
        "bass": "song from track",
        "guitar": "guitar from track",
        "snare": "kit from drums",
    }
    assert sorted(path.name for path in out.iterdir()) == ["bass.wav", "guitar.wav", "snare.wav"]
    assert len(uvr.runs) == 3


def test_a_split_can_start_from_a_stem(song, tmp_path):
    splitter = StemSplitter(FakeUvr(), MODELS)
    assert splitter.stems_from("drums") == ("kick", "snare")
    assert splitter.models_for(["kick"], "drums") == ["kit"]
    assert splitter.split(song, tmp_path / "out", ["kick"], source="drums").keys() == {"kick"}


def test_what_cannot_be_made_is_refused_before_anything_runs(song, tmp_path):
    uvr = FakeUvr()
    with pytest.raises(PipelineError, match=r"no model makes 'horns'.*drums, bass"):
        StemSplitter(uvr, MODELS).split(song, tmp_path / "out", ["bass", "horns"], source="song")
    with pytest.raises(PipelineError, match="no model makes 'song' from 'drums'"):
        StemSplitter(uvr, MODELS).models_for(["bass"], "drums")
    looped = {"a": model("x", starts_from="y"), "b": model("y", starts_from="x")}
    with pytest.raises(PipelineError, match="start from what another makes"):
        StemSplitter(uvr, looped).models_for(["x"], "song")
    with pytest.raises(PipelineError, match="not found"):
        StemSplitter(uvr, MODELS).split(tmp_path / "no.flac", tmp_path / "out", ["bass"], source="song")
    with pytest.raises(PipelineError, match="not empty"):
        StemSplitter(uvr, MODELS).split(song, tmp_path, ["bass"], source="song")
    assert uvr.runs == []


def test_a_model_that_makes_something_else_is_reported(song, tmp_path):
    class Wrong(FakeUvr):
        def separate(self, chosen, audio, out):
            return {"vocals": audio}

    with pytest.raises(PipelineError, match="model guitar made vocals, not guitar"):
        StemSplitter(Wrong(), MODELS).split(song, tmp_path / "out", ["guitar"], source="song")
