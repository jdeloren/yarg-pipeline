import pytest

from yarg_pipeline.charting.profile import ChartProfile, EnergyProfile, Section, SongProfile
from yarg_pipeline.errors import PipelineError
from yarg_pipeline.midi import DIFFICULTY_BASE_PITCH, Note
from yarg_pipeline.reaper.charting_project import ChartingProject
from yarg_pipeline.workflows.energizer import Energizer


@pytest.fixture
def song(project_file, tmp_path):
    """Write a project with guitar, bass, drums and vocals playing throughout."""
    text = project_file.read_text("utf-8")
    start, end = text.index("  <TRACK {B}"), text.index("  <TRACK {E}")
    names = ("PART DRUMS", "PART GUITAR", "PART BASS", "PART VOCALS")
    tracks = [text[start:end].replace("PART DRUMS", name) for name in names]
    project_file.write_text(text[:start] + "".join(tracks) + text[end:], "utf-8")
    project = ChartingProject(project_file)
    struck = [Note(beat, pitch) for beat in range(8, 64) for pitch in DIFFICULTY_BASE_PITCH.values()]
    crash = [Note(beat, 100) for beat in range(8, 64, 16)]
    sung = [Note(beat, 60) for beat in range(8, 64)] + [Note(beat, 105, 6) for beat in range(8, 64, 8)]
    for name in names:
        notes = sung if name == "PART VOCALS" else [*struck, *(crash if name == "PART DRUMS" else [])]
        project.replace_part(name, notes, length_s=60)
    path = tmp_path / "played.rpp"
    project.save_copy(path)
    return path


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
