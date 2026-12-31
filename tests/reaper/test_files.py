import pytest

from yarg_pipeline.errors import PipelineError
from yarg_pipeline.reaper.files import read_project, write_new_copy


def test_stray_bytes_survive_a_copy(tmp_path):
    source, target = tmp_path / "a.rpp", tmp_path / "b.rpp"
    source.write_bytes("エア\r\n".encode() + b"\xff\r\n")
    write_new_copy(source, target, read_project(source))
    assert target.read_bytes() == source.read_bytes()


def test_a_copy_never_overwrites_or_leaves_the_folder(project_file, tmp_path):
    with pytest.raises(PipelineError, match="already exists"):
        write_new_copy(project_file, project_file, "")
    with pytest.raises(PipelineError, match="beside the original"):
        write_new_copy(project_file, tmp_path / "other" / "b.rpp", "")


def test_an_unreadable_project_is_reported(tmp_path):
    with pytest.raises(PipelineError, match="could not read"):
        read_project(tmp_path / "missing.rpp")
