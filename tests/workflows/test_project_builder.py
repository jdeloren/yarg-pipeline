import numpy as np
import pytest
import soundfile as sf

from yarg_pipeline.errors import PipelineError
from yarg_pipeline.reaper.charting_project import ChartingProject
from yarg_pipeline.workflows.project_builder import ProjectBuilder

RATE = 44100
LENGTH_S = 30


@pytest.fixture
def new_stems(make_clicks, tmp_path):
    """Write drums at 120 BPM from 0.25 s, and a bass whose note changes with each bar from the second beat."""
    sf.write(tmp_path / "stick.wav", np.zeros(400), RATE)
    seconds = np.arange(LENGTH_S * RATE) / RATE
    pitch = np.array([110, 146.8, 98, 130.8])[((seconds - 0.75) // 2).astype(int) % 4]
    sf.write(tmp_path / "bass.wav", 0.3 * np.sin(2 * np.pi * pitch * seconds), RATE)
    drums = make_clicks("new drums.wav", np.arange(0.25, LENGTH_S - 0.5, 0.5), LENGTH_S)
    return {"bass": tmp_path / "bass.wav", "drums": drums}


def test_a_new_song_is_laid_out_like_the_template_without_its_song(project_file, new_stems, tmp_path):
    (tmp_path / "songs").mkdir()
    target = tmp_path / "songs" / "new.rpp"
    start = ProjectBuilder(project_file, new_stems).build(target)
    assert start.tempo.bpm == pytest.approx(120, abs=0.01)
    assert start.first_bar_s == pytest.approx(0.75, abs=0.02)
    assert start.bar_lead > 0.2
    project = ChartingProject(target)
    assert project.stem_tracks == ["DRUMS", "BASS"]
    assert project.song_start_s == pytest.approx(12 * 0.5 - 0.75, abs=0.02)
    assert project.length_s == pytest.approx(project.song_start_s + LENGTH_S, abs=0.01)
    assert project.notes("PART DRUMS") == []
    assert len(project.notes("BEAT")) == np.ceil(project.length_s / (60 / start.tempo.bpm))
    assert [sound for _, sound in project.count_in] == [(tmp_path / "stick.wav").resolve()]
    with pytest.raises(PipelineError, match="already exists"):
        ProjectBuilder(project_file, new_stems).build(target)


def test_what_is_given_is_not_looked_for(project_file, new_stems, tmp_path):
    start = ProjectBuilder(project_file, new_stems).build(tmp_path / "new.rpp", bpm=120, first_bar_s=0.25)
    assert (start.first_bar_s, start.bar_lead) == (0.25, None)


def test_what_cannot_be_built_is_refused(project_file, new_stems, tmp_path):
    with pytest.raises(PipelineError, match="need drums"):
        ProjectBuilder(project_file, {"bass": new_stems["bass"]})
    with pytest.raises(PipelineError, match="is not a folder"):
        ProjectBuilder(project_file, new_stems).build(tmp_path / "none" / "new.rpp", bpm=120)
