import pytest
from tests.conftest import PROJECT

from yarg_pipeline.errors import PipelineError
from yarg_pipeline.midi import Note
from yarg_pipeline.reaper.project import Project


def test_an_unchanged_project_keeps_every_line():
    assert Project(PROJECT).text == PROJECT


def test_tracks_and_audio_are_read():
    project = Project(PROJECT)
    assert project.track_names == ["drums", "COUNTIN", "PART DRUMS", "BEAT"]
    assert project.audio_positions_s("drums") == [4]
    assert project.audio_positions_s("PART DRUMS") == []


def test_audio_moves_correctly_after_the_tempo_map_shrinks():
    project = Project(PROJECT)
    project.replace_tempo(100)
    project.move_audio("drums", [7.2])
    old = PROJECT.splitlines()
    new = project.text.splitlines()
    assert [line for line in new if line not in old] == [
        "  TEMPO 100.000000 4 4",
        "    PT 0 100.000000 1 262148",
        "      POSITION 7.200000000",
    ]
    assert [point.bpm for point in project.tempo_map.points] == [100]


def test_new_notes_keep_the_setup_events_and_settings_but_not_the_old_chart():
    project = Project(PROJECT)
    project.replace_notes("PART DRUMS", [Note(1, 96), Note(9, 97, 1)], length_s=5)
    block = project.text.split('NAME "PART DRUMS"')[1].split("<TRACK")[0]
    assert '<X 0 0 0 0 3 "PART DRUMS"' in block and "[play]" not in block
    assert "E 480 90 60 60" in block and "E 3780 90 61 60" in block
    assert block.index("HASDATA") < block.index("E 480") < block.index("GUID {C}")
    assert "LENGTH 5.000000000" in block


def test_a_missing_track_or_a_gradual_tempo_is_refused():
    with pytest.raises(PipelineError, match="no PART BASS"):
        Project(PROJECT).replace_notes("PART BASS", [], length_s=5)
    with pytest.raises(PipelineError, match="gradual"):
        _ = Project(PROJECT.replace("60.0000000000 1", "60.0000000000 0")).tempo_map


def test_notes_added_in_place_of_some_leave_the_rest_of_the_track_alone():
    project = Project(PROJECT)
    before = project.notes("PART DRUMS")
    assert before == [Note(2, 0x60, 0.25, 0x60)]
    project.add_notes("PART DRUMS", [Note(1, 84), Note(3, 84, 1)], instead_of=range(84, 89))
    project.add_notes("PART DRUMS", [Note(5, 84)], instead_of=range(84, 89))
    assert sorted(project.notes("PART DRUMS"), key=lambda note: note.beat) == [*before, Note(5, 84)]
    assert "[play]" in project.text
    assert "LENGTH 10" in project.text
