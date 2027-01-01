import pytest
from tests.conftest import PROJECT

from yarg_pipeline.errors import PipelineError
from yarg_pipeline.reaper.charting_project import ChartingProject
from yarg_pipeline.reaper.project import Project

LATE_STEM = PROJECT.split("  <TRACK {D}")[0].split("  <TRACK {A}")[1].replace("NAME drums", "NAME bass")


def test_the_count_in_is_not_a_stem_and_the_song_starts_with_its_stems(project_file):
    project = ChartingProject(project_file)
    assert project.stem_tracks == ["drums"]
    assert project.song_start_s == 4


def test_a_steady_tempo_puts_the_songs_first_beat_on_a_beat(project_file):
    project = ChartingProject(project_file)
    project.set_steady_tempo(100, first_beat_s=0.25)
    assert project.tempo_map.beat_at(project.song_start_s + 0.25) == pytest.approx(12)


@pytest.mark.parametrize(
    ("text", "problem"),
    [
        (PROJECT.replace("<SOURCE FLAC", "<SOURCE MIDI"), "no audio stems"),
        (
            PROJECT.replace(
                "  <TRACK {D}", f"  <TRACK {{F}}{LATE_STEM.replace('POSITION 4', 'POSITION 5')}  <TRACK {{D}}"
            ),
            "same time",
        ),
    ],
)
def test_stems_must_exist_and_start_together(tmp_path, text, problem):
    (tmp_path / "odd.rpp").write_text(text, encoding="utf-8")
    with pytest.raises(PipelineError, match=problem):
        _ = ChartingProject(tmp_path / "odd.rpp").song_start_s


def test_a_project_without_a_beat_track_is_left_without_one(tmp_path):
    (tmp_path / "plain.rpp").write_text(PROJECT.replace("NAME BEAT", "NAME other"), encoding="utf-8")
    project = ChartingProject(tmp_path / "plain.rpp")
    project.rebuild_beat_track(length_s=10)
    project.save_copy(tmp_path / "copy.rpp")
    assert "BEAT" not in Project((tmp_path / "copy.rpp").read_text(encoding="utf-8")).track_names


def test_a_stem_is_added_muted_in_time_and_with_its_own_ids(project_file, tmp_path):
    (tmp_path / "guitar.wav").touch()
    project = ChartingProject(project_file)
    project.add_stem("GUITAR STEM", tmp_path / "guitar.wav")
    project.save_copy(tmp_path / "copy.rpp")
    copy = ChartingProject(tmp_path / "copy.rpp")
    assert copy.stem_tracks == ["drums", "GUITAR STEM"]
    assert copy.song_start_s == 4
    text = (tmp_path / "copy.rpp").read_text(encoding="utf-8")
    assert "<SOURCE WAVE" in text.split('NAME "GUITAR STEM"')[1].split("<TRACK")[0]
    with pytest.raises(PipelineError, match="already has"):
        copy.add_stem("drums", tmp_path / "guitar.wav")
    with pytest.raises(PipelineError, match="is not a"):
        copy.add_stem("other", tmp_path / "missing.wav")


def test_an_outline_writes_the_sections_and_cuts_the_song_at_its_end(project_file, tmp_path):
    text = project_file.read_text(encoding="utf-8").replace("NAME BEAT", "NAME EVENTS")
    project_file.write_text(text, encoding="utf-8")
    project = ChartingProject(project_file)
    stem = project.stem_tracks[0]
    length_s = Project(text).audio_length_s(stem)
    project.outline({"intro": 0, "verse_1": length_s / 4}, end_s=length_s / 2)
    project.save_copy(tmp_path / "out.rpp")
    made = Project((tmp_path / "out.rpp").read_text(encoding="utf-8"))
    order = [made.text.index(f" [{name}]") for name in ("prc_intro", "prc_verse_1", "music_end", "end")]
    assert order == sorted(order)
    assert made.audio_length_s(stem) == pytest.approx(length_s / 2)
    with pytest.raises(PipelineError, match="solo starts after the song ends"):
        project.outline({"solo": length_s})


def test_new_stems_take_the_place_of_old_ones_and_only_one_of_each_is_heard(project_file, tmp_path):
    for name in ("drums.wav", "bass.wav"):
        (tmp_path / name).touch()
    text = project_file.read_text("utf-8").replace("    NAME drums\n", "    NAME drums\n    MUTESOLO 0 0 0\n")
    project_file.write_text(text, "utf-8")
    project = ChartingProject(project_file)
    project.add_stem("DRUMS (old)", tmp_path / "drums.wav")
    project.use_stems({"drums": tmp_path / "drums.wav", "bass": tmp_path / "bass.wav"})
    project.save_copy(tmp_path / "copy.rpp")
    copy = ChartingProject(tmp_path / "copy.rpp")
    assert copy.stem_tracks == ["drums", "DRUMS (old)", "BASS"]
    assert copy.song_start_s == 4
    made = (tmp_path / "copy.rpp").read_text("utf-8")
    tracks = {name: made.split(f"NAME {name}\n")[1].split("<TRACK")[0] for name in ("drums", '"DRUMS (old)"', '"BASS"')}
    assert ["MUTESOLO 0" in track for track in tracks.values()] == [True, False, True]
    assert str((tmp_path / "drums.wav").resolve()) in tracks["drums"]
    assert str((tmp_path / "bass.wav").resolve()) in tracks['"BASS"']


def test_every_track_ends_with_the_song_and_keeps_what_is_on_it(project_file, tmp_path):
    project = ChartingProject(project_file)
    drums, start_s = project.notes("PART DRUMS"), project.song_start_s
    project.end_together(30)
    project.save_copy(tmp_path / "out.rpp")
    made = Project((tmp_path / "out.rpp").read_text(encoding="utf-8"))
    assert made.audio_length_s("drums") == pytest.approx(30)
    assert made.text.count(f"LENGTH {start_s + 30:.9f}") == len(made.midi_tracks) == 2
    assert made.notes("PART DRUMS") == drums
