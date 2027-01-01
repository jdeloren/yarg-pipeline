"""Reads projects, and writes changed ones only as new files."""

from pathlib import Path

from yarg_pipeline.errors import PipelineError

# REAPER can leave stray bytes in a project; these settings carry them through unchanged.
_ENCODING = "utf-8"
_KEEP_STRAY_BYTES = "surrogateescape"


def read_project(path: Path) -> str:
    """Return a project's text."""
    try:
        return path.read_text(encoding=_ENCODING, errors=_KEEP_STRAY_BYTES)
    except OSError as error:
        raise PipelineError(f"could not read {path}: {error.strerror}") from error


def require_new_copy(source: Path, target: Path) -> None:
    """Refuse a target that would overwrite a file, or break the project's relative audio paths."""
    if target.exists():
        raise PipelineError(f"{target} already exists")
    if source.resolve().parent != target.resolve().parent:
        raise PipelineError("keep the copy beside the original, so its relative audio paths still work")


def write_new_project(target: Path, text: str) -> None:
    """Write a project that names every file by its whole path, so it can go in any folder."""
    if target.exists():
        raise PipelineError(f"{target} already exists")
    if not target.parent.is_dir():
        raise PipelineError(f"{target.parent} is not a folder")
    target.write_text(text, encoding=_ENCODING, errors=_KEEP_STRAY_BYTES, newline="\r\n")


def write_new_copy(source: Path, target: Path, text: str) -> None:
    """Write a changed copy of a project beside the original."""
    require_new_copy(source, target)
    target.write_text(text, encoding=_ENCODING, errors=_KEEP_STRAY_BYTES, newline="\r\n")
