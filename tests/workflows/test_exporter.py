import mido
import numpy as np
import pytest
import soundfile as sf

from yarg_pipeline.charting.profile import Section, SongProfile
from yarg_pipeline.errors import PipelineError
from yarg_pipeline.reaper.charting_project import ChartingProject
from yarg_pipeline.workflows.exporter import Exporter
from yarg_pipeline.yarg.song_details import Difficulty, SongDetails

RATE = 44100
LEAD_IN_S = 4
DETAILS = SongDetails(
    title="What?",
    artist="A & B",
    album="C",
    year=2009,
    genre="Rock",
    charter="D",
    rating="family friendly",
    difficulty=Difficulty(guitar=2, bass=3, drums=3, vocals=4, band=3),
)


@pytest.fixture
def stems(tmp_path):
    """Write a click at the start of each stem, and the sound of the count-in."""
    click = np.zeros(RATE, dtype="float32")
    click[:200] = 0.5
    sf.write(tmp_path / "stick.wav", click[:400], RATE)
    folder = tmp_path / "stems"
    folder.mkdir()
    for name in ("guitar", "bass", "drums", "vocals", "other", "piano"):
        sf.write(folder / f"{name}.wav", click, RATE)
    return {file.stem: file for file in folder.iterdir()}


def first_sound_s(file):
    """Return when a file is first heard."""
    sound, rate = sf.read(file, always_2d=True)
    return np.argmax(np.abs(sound).max(axis=1) > 0.1) / rate


def test_a_song_folder_holds_the_chart_the_stems_and_the_details(song, stems, tmp_path):
    cover = tmp_path / "front.JPG"
    cover.write_bytes(b"picture")
    sections = SongProfile(sections=(Section(name="verse", at_s=0), Section(name="chorus_1", at_s=20)))
    songs = tmp_path / "songs"
    songs.mkdir()
    exporter = Exporter(song, DETAILS.model_copy(update={"cover": cover}), sections)
    folder, report = exporter.export(songs, stems)
    assert folder.name == "A & B - What"
    assert report.problems == ()
    assert {file.name for file in folder.iterdir()} == {
        *("notes.mid", "song.ini", "album.jpg"),
        *("guitar.ogg", "rhythm.ogg", "drums.ogg", "vocals.ogg", "song.ogg"),
    }
    assert len({sf.info(file).frames for file in folder.glob("*.ogg")}) == 1
    assert first_sound_s(folder / "guitar.ogg") == pytest.approx(LEAD_IN_S, abs=0.01)
    assert first_sound_s(folder / "song.ogg") == pytest.approx(0, abs=0.01)
    details = (folder / "song.ini").read_text("utf-8")
    assert "preview_start_time = 24000\n" in details
    assert "diff_vocals = 4\n" in details
    assert "diff_keys = -1\n" in details
    assert "\nrating = 1\n" in details
    with pytest.raises(PipelineError, match="already exists"):
        exporter.export(songs, stems)
    assert exporter.export(songs, stems, replace=True)[0] == folder


def test_the_midi_file_has_every_note_where_the_project_has_it(song, tmp_path):
    project = ChartingProject(song)
    project.export_midi(tmp_path / "notes.mid")
    midi = mido.MidiFile(tmp_path / "notes.mid")
    assert [track.name for track in midi.tracks] == ["TEMPO TRACK", *project.charted_parts, "BEAT"]
    for track in midi.tracks[1:-1]:
        tick, starts = 0, []
        for message in track:
            tick += message.time
            if message.type == "note_on" and message.velocity:
                starts.append((tick / midi.ticks_per_beat, message.note))
        assert sorted(starts) == sorted((note.beat, note.pitch) for note in project.notes(track.name))
    assert midi.length <= project.length_s + 0.01


def test_what_cannot_be_exported_is_refused(song, stems, tmp_path):
    with pytest.raises(PipelineError, match="is not a folder"):
        Exporter(song, DETAILS, SongProfile()).export(tmp_path / "none", stems)
    with pytest.raises(PipelineError, match=r"not a \.png or \.jpg"):
        Exporter(song, DETAILS.model_copy(update={"cover": tmp_path / "none.png"}), SongProfile())
    unrated = DETAILS.model_copy(update={"difficulty": Difficulty(band=1)})
    with pytest.raises(PipelineError, match="PART GUITAR needs a difficulty"):
        Exporter(song, unrated, SongProfile()).export(tmp_path, stems)
    assert not (tmp_path / "A & B - What").exists()
