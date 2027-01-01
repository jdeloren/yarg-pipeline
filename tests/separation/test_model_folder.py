import hashlib
import json

import pytest

from yarg_pipeline.errors import PipelineError
from yarg_pipeline.separation.model_folder import ModelFolder


@pytest.fixture
def download(tmp_path):
    weights, config = tmp_path / "strings.ckpt", tmp_path / "strings.yaml"
    weights.write_bytes(b"start" + bytes(10_000 * 1024))
    config.write_text("model:\n  freqs_per_bands: [2]\n", encoding="utf-8")
    return weights, config


def register(folder):
    return json.loads((folder / "MDX_Net_Models/model_data/model_data.json").read_text(encoding="utf-8"))


def test_a_model_is_copied_and_registered_beside_those_already_there(download, tmp_path):
    weights, config = download
    folder, plain = tmp_path / "models", tmp_path / "plain.yaml"
    assert ModelFolder(folder).install(weights, config) == "strings.ckpt"
    plain.write_text("model:\n  dim: 2\n", encoding="utf-8")
    other = tmp_path / "other.ckpt"
    other.write_bytes(b"other")
    ModelFolder(folder).install(other, plain, sha256=hashlib.sha256(b"other").hexdigest().upper())
    assert register(folder) == {
        hashlib.md5(bytes(10_000 * 1024)).hexdigest(): {"config_yaml": "strings.yaml", "is_roformer": True},
        hashlib.md5(b"other").hexdigest(): {"config_yaml": "plain.yaml", "is_roformer": False},
    }
    assert (folder / "MDX_Net_Models/strings.ckpt").read_bytes() == weights.read_bytes()


def test_a_bad_download_or_a_clash_is_refused(download, tmp_path):
    weights, config = download
    folder = tmp_path / "models"
    with pytest.raises(PipelineError, match="damaged"):
        ModelFolder(folder).install(weights, config, sha256="00")
    assert not folder.exists()
    with pytest.raises(PipelineError, match="not found"):
        ModelFolder(folder).install(weights, tmp_path / "none.yaml")
    ModelFolder(folder).install(weights, config)
    weights.write_bytes(b"changed")
    with pytest.raises(PipelineError, match="not the same"):
        ModelFolder(folder).install(weights, config)
