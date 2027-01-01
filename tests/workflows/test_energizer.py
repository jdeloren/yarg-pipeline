import pytest

from yarg_pipeline.charting.profile import ChartProfile, EnergyProfile, Section, SongProfile
from yarg_pipeline.errors import PipelineError
from yarg_pipeline.reaper.charting_project import ChartingProject
from yarg_pipeline.workflows.energizer import Energizer

PROFILE = ChartProfile(
    song=SongProfile(sections=(Section(name="verse", at_s=0), Section(name="solo", at_s=20, solo=("guitar",)))),
    energy=EnergyProfile(fewest=2),
)


def test_energy_solos_and_fills_are_added_and_every_note_stays(song, tmp_path):
    out = tmp_path / "out.rpp"
    report = Energizer(song, out, PROFILE).run()
    assert any("BAND-WIDE" in line for line in report)
    before, after = ChartingProject(song), ChartingProject(out)
    for name in ("PART DRUMS", "PART GUITAR", "PART BASS", "PART VOCALS"):
        marked = [note for note in after.notes(name) if note.pitch == 116]
        assert len(marked) >= 2
        markers = {116, 103, *range(120, 125)}
        kept = [note for note in after.notes(name) if note.pitch not in markers]
        assert sorted(kept, key=lambda n: (n.beat, n.pitch)) == sorted(
            before.notes(name), key=lambda n: (n.beat, n.pitch)
        )
    [solo] = [note for note in after.notes("PART GUITAR") if note.pitch == 103]
    assert solo.beat == round(after.tempo_map.beat_at(after.song_start_s + 20))
    phrases = {(note.beat, note.length_beats) for note in after.notes("PART VOCALS") if note.pitch == 105}
    assert {(n.beat, n.length_beats) for n in after.notes("PART VOCALS") if n.pitch == 116} <= phrases


def test_adding_energy_again_replaces_it(song, tmp_path):
    once, twice = tmp_path / "once.rpp", tmp_path / "twice.rpp"
    Energizer(song, once, PROFILE).run()
    Energizer(once, twice, PROFILE).run()
    assert once.read_text("utf-8") == twice.read_text("utf-8")


def test_a_part_without_every_difficulty_is_refused(project_file, tmp_path):
    with pytest.raises(PipelineError, match="finish every difficulty"):
        Energizer(project_file, tmp_path / "out.rpp", ChartProfile())
