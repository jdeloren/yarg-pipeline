import ast
from pathlib import Path

import yarg_pipeline

SOURCE = Path(yarg_pipeline.__file__).parent

# Written before the structure in docs/CONVENTIONS.md. Convert one and take it off; add none.
NOT_YET_CONVERTED = {
    "audio/gate.py",
    "audio/tempo.py",
    "charting/quantize.py",
    "cli/audio.py",
    "cli/doctor.py",
    "cli/main.py",
    "reaper/midi_source.py",
    "reaper/migration.py",
    "reaper/project.py",
    "reaper/tempo_map.py",
    "separation/uvr.py",
    "transcription/strums.py",
    "yarg/song_folder.py",
}


def has_private_function(path):
    body = ast.parse(path.read_text(encoding="utf-8")).body
    return any(isinstance(item, ast.FunctionDef | ast.AsyncFunctionDef) and item.name.startswith("_") for item in body)


def test_only_files_waiting_to_be_converted_have_private_functions_outside_a_class():
    found = {path.relative_to(SOURCE).as_posix() for path in SOURCE.rglob("*.py") if has_private_function(path)}
    assert found == NOT_YET_CONVERTED
