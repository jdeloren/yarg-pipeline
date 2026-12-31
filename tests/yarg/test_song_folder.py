import mido
import pytest

from yarg_pipeline.errors import PipelineError
from yarg_pipeline.yarg.song_folder import check_song_folder

DETAILS = "name = A\nartist = B\ncharter = C\n"


def make_song(folder, pitches=(60, 72, 84, 96), details=DETAILS, midi_type=1):
    midi = mido.MidiFile(type=midi_type)
    midi.tracks.append(mido.MidiTrack())
    for name, played in (("PART DRUMS", pitches), ("PART BASS", ())):
        track = mido.MidiTrack([mido.MetaMessage("track_name", name=name)])
        for pitch in played:
            track.append(mido.Message("note_on", note=pitch, velocity=96, time=480))
            track.append(mido.Message("note_off", note=pitch, time=120))
        midi.tracks.append(track)
    midi.save(folder / "notes.mid")
    (folder / "song.ini").write_text("[song]\n" + details, encoding="utf-8")
    (folder / "song.ogg").touch()


def test_a_complete_song_passes_and_empty_tracks_are_ignored(tmp_path):
    make_song(tmp_path)
    report = check_song_folder(tmp_path)
    assert report.problems == ()
    assert list(report.note_counts) == ["PART DRUMS"]


@pytest.mark.parametrize(
    ("song", "problem"),
    [
        ({"pitches": (72, 84, 96)}, "PART DRUMS has no easy notes"),
        ({"pitches": ()}, "no charted five-lane or drum parts"),
        ({"details": "name = A\nartist = B\n"}, "song.ini has no charter"),
        ({"details": DETAILS + "song_length = 500\n"}, "notes.mid runs 2.5s but song_length is 0.5s"),
    ],
)
def test_each_problem_is_named(tmp_path, song, problem):
    make_song(tmp_path, **song)
    assert check_song_folder(tmp_path).problems == (problem,)


def test_an_empty_folder_reports_everything_missing(tmp_path):
    assert len(check_song_folder(tmp_path).problems) == 3


def test_a_file_yarg_cannot_read_is_refused(tmp_path):
    make_song(tmp_path, midi_type=2)
    with pytest.raises(PipelineError, match="type 2"):
        check_song_folder(tmp_path)
