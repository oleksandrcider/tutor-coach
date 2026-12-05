"""Keep test runs out of the real trace log (.cache/traces) and out of Langfuse."""

from __future__ import annotations

import pytest

from tutor_coach import tracing


@pytest.fixture(autouse=True)
def _isolated_traces(tmp_path, monkeypatch):
    monkeypatch.setattr(tracing, "TRACE_DIR", tmp_path / "traces")
    monkeypatch.setattr(tracing, "_langfuse", False)   # never export test spans to Langfuse
