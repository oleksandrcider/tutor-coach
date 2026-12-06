"""Keep test runs out of the real trace log (.cache/traces), out of Langfuse, and off the paid API."""

from __future__ import annotations

import pytest

from tutor_coach import tracing
from tutor_coach.components import feedback_generator
from tutor_coach.llm import CallResult

FEEDBACK_TEXT = "Generated feedback for this drill.\n\nSecond paragraph."


@pytest.fixture(autouse=True)
def _isolated_traces(tmp_path, monkeypatch):
    monkeypatch.setattr(tracing, "TRACE_DIR", tmp_path / "traces")
    monkeypatch.setattr(tracing, "_langfuse", False)   # never export test spans to Langfuse


@pytest.fixture(autouse=True)
def _no_real_llm_calls(tmp_path, monkeypatch):
    """Tests must mock the LLM: creating an API client fails the test instead of spending money, and the real
    cache is out of reach, so a cached answer can't hide an unmocked call."""
    from tutor_coach import llm

    def refuse(*_a, **_k):
        raise AssertionError("a test tried to call the Anthropic API; mock the component instead")

    monkeypatch.setattr(llm, "CACHE_DIR", tmp_path / "llm-cache")
    monkeypatch.setattr(llm, "_client", None)
    monkeypatch.setattr(llm.anthropic, "Anthropic", refuse)


@pytest.fixture(autouse=True)
def _no_feedback_llm(monkeypatch):
    """The feedback generator is an LLM call since D-18; tests get a fixed text unless they patch it themselves."""
    def fake(**kw):
        return CallResult(kw["output_model"](text=FEEDBACK_TEXT), kw["model"], kw["prompt_version"], 0, 0, 0.0,
                          cached=False)
    monkeypatch.setattr(feedback_generator, "structured_call", fake)
