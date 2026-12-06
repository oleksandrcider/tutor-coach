"""Keep test runs out of the real trace log (.cache/traces), out of Langfuse, and off the paid API."""

from __future__ import annotations

import pytest

from tutor_coach import tracing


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
