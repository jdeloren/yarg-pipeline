import numpy as np
import pytest
import soundfile as sf

from yarg_pipeline.midi import DIFFICULTY_BASE_PITCH, Note
from yarg_pipeline.reaper.charting_project import ChartingProject

RATE = 44100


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
