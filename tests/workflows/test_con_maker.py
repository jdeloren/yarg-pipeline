import shutil
import subprocess
from pathlib import Path

import pytest
import soundfile as sf
from PIL import Image

from yarg_pipeline.charting.profile import SongProfile
from yarg_pipeline.config import MagmaSettings
from yarg_pipeline.errors import PipelineError
from yarg_pipeline.workflows.con_maker import ConMaker
from yarg_pipeline.yarg.song_details import Difficulty, SongDetails

PROGRAMS = MagmaSettings(compiler=Path("magma.exe"), onyx=Path("onyx.exe"))


@pytest.fixture
def details(tmp_path):
    """Return the details of a song with a cover."""
    Image.new("RGB", (300, 300), (9, 9, 200)).save(tmp_path / "cover.png")
    return SongDetails(
        title="What?",
        artist="The Longest Name There Is",
        album="C",
        year=2009,
        genre="Rock",
        charter="D",
        cover=tmp_path / "cover.png",
        difficulty=Difficulty(guitar=2, bass=3, drums=3, vocals=4, band=3),
    )


@pytest.fixture
def programs(monkeypatch, magma_listing, tmp_path):
    """Stand in for Magma and Onyx, keeping what each was given in a folder of its own."""

    def run(command, **_):
        exe, *arguments = command
        if exe == "magma.exe":
            project, target = map(Path, arguments)
            shutil.copytree(project.parent, tmp_path / "compiled")
            target.write_bytes(b"compiled")
            return subprocess.CompletedProcess(command, 0, "NOTIFY: nothing much\n")
        action, source, _, target = arguments
        if action == "extract":
            Path(target).mkdir()
            (Path(target) / "songs.dta").write_text(magma_listing, "latin-1")
            for name in ("audio.mogg", "notes.mid", "song.milo"):
                (Path(target) / name).write_text(name, "utf-8")
        else:
            shutil.copytree(source, tmp_path / "packed")
            Path(target).write_bytes(b"CON ")
        return subprocess.CompletedProcess(command, 0, "", "")

    monkeypatch.setattr(subprocess, "run", run)


@pytest.mark.usefixtures("programs")
def test_a_con_file_is_packed_from_what_magma_compiled(song, details, stems, tmp_path):
    maker = ConMaker(song, details, SongProfile(), PROGRAMS)
    target, remarks = maker.make(tmp_path, stems)
    assert target.name == "The Longest Name There Is - What_rb3con"
    assert target.read_bytes() == b"CON "
    assert remarks == ["NOTIFY: nothing much"]
    name = "whatthelongestnamethereis"
    packed = tmp_path / "packed" / "songs"
    assert {str(file.relative_to(packed).as_posix()) for file in packed.rglob("*.*")} == {
        "songs.dta",
        *(f"{name}/{name}.mogg", f"{name}/{name}.mid"),
        *(f"{name}/gen/{name}.milo_xbox", f"{name}/gen/{name}_keep.png_xbox"),
    }
    compiled = tmp_path / "compiled"
    written = {file.name for file in compiled.glob("*.wav")}
    assert written == {"guitar.wav", "bass.wav", "drum_kit.wav", "vocals.wav", "backing.wav", "voice.wav"}
    assert sf.info(compiled / "guitar.wav").subtype == "PCM_24"
    guitar, voice = sf.read(compiled / "guitar.wav")[0], sf.info(compiled / "voice.wav")
    assert abs(guitar).max() == pytest.approx(0.25, abs=0.01)
    assert (voice.samplerate, voice.channels) == (16000, 1)
    with pytest.raises(PipelineError, match="already exists"):
        maker.make(tmp_path, stems)


def test_what_cannot_be_made_is_refused(song, details, stems, tmp_path):
    with pytest.raises(PipelineError, match="needs a cover"):
        ConMaker(song, details.model_copy(update={"cover": None}), SongProfile(), PROGRAMS)
    with pytest.raises(PipelineError, match="is not a folder"):
        ConMaker(song, details, SongProfile(), PROGRAMS).make(tmp_path / "none", stems)


@pytest.mark.usefixtures("programs")
def test_a_song_needs_a_letter_its_files_can_be_named_by(song, details, stems, tmp_path):
    unnamed = details.model_copy(update={"title": "\u00e9", "artist": "!"})
    with pytest.raises(PipelineError, match="need a letter"):
        ConMaker(song, unnamed, SongProfile(), PROGRAMS).make(tmp_path, stems)
