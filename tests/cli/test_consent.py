import pytest
import typer

from yarg_pipeline.cli import consent
from yarg_pipeline.cli.consent import allow_web
from yarg_pipeline.errors import PipelineError


def test_the_web_is_used_only_when_allowed(monkeypatch):
    allow_web("a.com", "the title", yes=True)
    monkeypatch.setattr(consent.sys.stdin, "isatty", lambda: False, raising=False)
    with pytest.raises(PipelineError, match="add --yes"):
        allow_web("a.com", "the title", yes=False)
    monkeypatch.setattr(consent.sys.stdin, "isatty", lambda: True, raising=False)
    monkeypatch.setattr(typer, "confirm", lambda question: "a.com" in question)
    allow_web("a.com", "the title", yes=False)
    with pytest.raises(PipelineError, match="nothing was looked up"):
        allow_web("b.com", "the title", yes=False)


def test_no_answer_means_no(monkeypatch):
    def leave(question):
        raise typer.Abort

    monkeypatch.setattr(consent.sys.stdin, "isatty", lambda: True, raising=False)
    monkeypatch.setattr(typer, "confirm", leave)
    with pytest.raises(PipelineError, match="nothing was looked up"):
        allow_web("a.com", "the title", yes=False)
