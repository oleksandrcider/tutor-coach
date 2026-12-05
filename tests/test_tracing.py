"""Tracing: local JSON lines always; Langfuse generation/span with metadata only, when a client exists."""

from __future__ import annotations

import json
from contextlib import contextmanager

import pytest

from tutor_coach import tracing


class FakeObs:
    def __init__(self):
        self.updates = {}

    def update(self, **kw):
        self.updates |= kw


class FakeClient:
    def __init__(self):
        self.started = []

    @contextmanager
    def start_as_current_observation(self, *, name, as_type):
        obs = FakeObs()
        self.started.append((name, as_type, obs))
        yield obs


def _lines():
    return [json.loads(x) for f in tracing.TRACE_DIR.glob("*.jsonl") for x in f.read_text().splitlines()]


def test_local_trace_without_langfuse():
    with tracing.span("step_grader", "d1") as rec:
        rec["verdict"] = "correct"
    (line,) = _lines()
    assert line["component"] == "step_grader" and line["status"] == "ok" and "latency_ms" in line


def test_llm_span_exports_generation_with_usage_and_no_io(monkeypatch):
    fake = FakeClient()
    monkeypatch.setattr(tracing, "_langfuse", fake)
    monkeypatch.delenv("LANGFUSE_CAPTURE_IO", raising=False)
    with tracing.span("explanation_grader", "d2", model="claude-sonnet-5-5", prompt_version="explanation_grader/v1") as rec:
        rec.update(input_tokens=100, output_tokens=20, cost_usd=0.0004, input="drill text", output="same")
    name, as_type, obs = fake.started[0]
    assert (name, as_type) == ("explanation_grader", "generation")
    u = obs.updates
    assert u["model"] == "claude-sonnet-5-5" and u["usage_details"] == {"input": 100, "output": 20}
    assert u["cost_details"] == {"total": 0.0004} and u["version"] == "explanation_grader/v1"
    assert "input" not in u and "output" not in u and "input" not in u["metadata"]


def test_error_is_exported_and_reraised(monkeypatch):
    fake = FakeClient()
    monkeypatch.setattr(tracing, "_langfuse", fake)
    with pytest.raises(ValueError), tracing.span("step_grader", "d3"):
        raise ValueError("boom")
    _, as_type, obs = fake.started[0]
    assert as_type == "span" and obs.updates["level"] == "ERROR" and "boom" in obs.updates["status_message"]
    assert _lines()[0]["status"] == "error"
