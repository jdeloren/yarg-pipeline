import pytest
from tests.conftest import PROJECT

from yarg_pipeline.audio.tempo_finder import SteadyTempo
from yarg_pipeline.charting.grid import Grid
from yarg_pipeline.errors import PipelineError
from yarg_pipeline.reaper.charting_project import ChartingProject
from yarg_pipeline.reaper.project import Project
from yarg_pipeline.workflows.retimer import Retimer

TEMPO = SteadyTempo(120, 0.5, 0)
# Beat 8 is 4 s, when the song starts; the project then plays at 60 BPM.
NOTES = """        E 4320 90 61 60
        E 60 80 61 00
        E 420 90 64 60
        E 240 80 64 00
        E 960 b0 7b 00"""


@pytest.fixture
def charted(project_file):
    old = PROJECT[PROJECT.index("        E 960 90 60 60") : PROJECT.index("        E 480 b0 7b 00")]
    text = PROJECT.replace(old, NOTES + "\n").replace("        E 960 b0 7b 00\n        E 480 b0 7b 00", NOTES[-24:], 1)
    project_file.write_text(text, encoding="utf-8")
    return project_file


def test_notes_move_to_the_sound_on_a_steady_beat_and_keep_their_lanes(charted, make_clicks, tmp_path):
    out = tmp_path / "out.rpp"
    assert ChartingProject(charted).expert_times_s("PART DRUMS") == pytest.approx([1.0, 2.0])
    retimer = Retimer(charted, out, TEMPO, Grid((2,)))
    assert len(retimer.add("PART DRUMS", make_clicks("t.wav", [1.1, 2.1], 8))) == 2
    fitted = retimer.add("PART DRUMS", make_clicks("u.wav", [1.0, 2.0], 8))
    assert [note.after_s for note in fitted] == pytest.approx([1.0, 2.0])
    retimer.save()
    made = Project(out.read_text(encoding="utf-8"))
    assert [point.bpm for point in made.tempo_map.points] == [120]
    start = made.audio_positions_s("drums")[0]
    times = [made.tempo_map.time_at(beat) - start for beat in made.note_beats("PART DRUMS", {0x61, 0x64})]
    assert times == pytest.approx([1.0, 2.0], abs=0.002)
    assert made.note_beats("PART DRUMS", {0x64}) == pytest.approx([made.tempo_map.beat_at(2 + start)], abs=0.005)
    assert charted.read_text(encoding="utf-8") != out.read_text(encoding="utf-8")


def test_a_project_without_notes_is_not_retimed(charted, tmp_path):
    with pytest.raises(PipelineError, match="none of the parts"):
        Retimer(charted, tmp_path / "out.rpp", TEMPO, Grid((2,))).save()
