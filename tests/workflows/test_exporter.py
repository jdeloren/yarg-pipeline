from math import ceil

import mido
import numpy as np
import pytest
import soundfile as sf

from yarg_pipeline.charting.profile import Section, SongProfile
from yarg_pipeline.errors import PipelineError
from yarg_pipeline.midi import Note
from yarg_pipeline.reaper.charting_project import ChartingProject
from yarg_pipeline.workflows.exporter import Exporter
from yarg_pipeline.workflows.finished_song import FinishedSong
from yarg_pipeline.yarg.song_details import Difficulty, SongDetails, Volume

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


def test_a_faint_instrument_is_turned_up(song, stems, tmp_path):
    louder = DETAILS.model_copy(update={"volume": Volume(bass=6)})
    folder, _ = Exporter(song, louder, SongProfile()).export(tmp_path, stems)
    guitar, bass = (abs(sf.read(folder / name)[0]).max() for name in ("guitar.ogg", "rhythm.ogg"))
    assert bass / guitar == pytest.approx(2, rel=0.05)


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


def test_the_beat_track_runs_to_the_last_beat_of_the_song(song, tmp_path):
    project = ChartingProject(song)
    last = ceil(project.tempo_map.beat_at(project.length_s)) - 1
    project.replace_part("BEAT", [Note(beat, 13) for beat in range(last - 2)], length_s=project.length_s)
    cut = song.with_name("cut.rpp")
    project.save_copy(cut)
    FinishedSong(cut, DETAILS, SongProfile()).export_midi(tmp_path / "notes.mid")
    midi = mido.MidiFile(tmp_path / "notes.mid")
    beats = [message for message in midi.tracks[-1] if message.type == "note_on" and message.velocity]
    assert len(beats) == last + 1
