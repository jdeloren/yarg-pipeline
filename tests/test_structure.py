import ast
from pathlib import Path

import yarg_pipeline

SOURCE = Path(yarg_pipeline.__file__).parent


def has_private_definition(path):
    """Return whether a file has a function or class at its top level that starts with an underscore."""
    body = ast.parse(path.read_text(encoding="utf-8")).body
    definitions = (item for item in body if isinstance(item, ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef))
    return any(item.name.startswith("_") for item in definitions)


def test_only_class_members_are_private():
    assert [path.relative_to(SOURCE).as_posix() for path in SOURCE.rglob("*.py") if has_private_definition(path)] == []
