"""Reply scorer: contract, happy path and malformed output with a mocked LLM."""

from __future__ import annotations

import json

import pytest
from pydantic import ValidationError

from tutor_coach import tracing
from tutor_coach.components import reply_scorer as rs
from tutor_coach.llm import CallResult, LLMError
from tutor_coach.taxonomy import REPLY_DIMENSIONS, TAXONOMY, ReplyLabel

DIALOGUE = {"item_id": "m_1#Expert", "dialogue": "Tutor: Solve it.\n Student: 12 + 10 = 22", "reply": "Only 12 eggs."}
DRILL = {"item_id": "d_1#t", "problem": "p", "steps": ["a", "b"], "student_explanation": "I added", "reply": "Look at b."}


def test_contract_needs_exactly_one_context():
    with pytest.raises(ValidationError):
        rs.Input(item_id="x", reply="r")
    with pytest.raises(ValidationError):
        rs.Input(**DIALOGUE, problem="p", steps=["a"])
    with pytest.raises(ValidationError):
        rs.Input(**{**DIALOGUE, "reply": ""})


def test_labels_and_dimensions_come_from_taxonomy():
    assert rs.LABELS == TAXONOMY["reply_quality"]["labels"] == [v.value for v in ReplyLabel]
    assert set(rs.Rating.model_fields) == {"rationale", *REPLY_DIMENSIONS}


def test_happy_path(monkeypatch):
    seen = {}

    def fake(**kw):
        seen.update(kw)
        out = kw["output_model"](rationale="hints at the eggs", **{d: "To some extent" for d in REPLY_DIMENSIONS})
        return CallResult(out, kw["model"], kw["prompt_version"], 100, 20, 0.001, cached=False)

    monkeypatch.setattr(rs, "structured_call", fake)
    out = rs.run(rs.Input(**DIALOGUE), model="m", prompt_version="reply_scorer/v1")
    assert out.error is None and out.labels == {d: ReplyLabel["To_some_extent"] for d in REPLY_DIMENSIONS}
    assert "{labels}" not in seen["system"] and "{dimensions}" not in seen["system"]
    assert all(d in seen["system"] for d in REPLY_DIMENSIONS) and all(lab in seen["system"] for lab in rs.LABELS)
    assert "<dialogue>" in seen["user"] and "Only 12 eggs." in seen["user"]


def test_drill_framing_shows_numbered_steps_and_explanation():
    text = rs.message(rs.Input(**DRILL))
    assert "Step 1: b" in text and "I added" in text and "<dialogue>" not in text and "Look at b." in text


def test_invalid_output_returns_explicit_error(monkeypatch):
    def fail(**kw):
        raise LLMError("invalid output after retry: bad label")

    monkeypatch.setattr(rs, "structured_call", fail)
    out = rs.run(rs.Input(**DIALOGUE), model="m", prompt_version="reply_scorer/v1")
    assert out.labels is None and "invalid output" in out.error
    trace = [json.loads(x) for x in next(tracing.TRACE_DIR.glob("*.jsonl")).read_text().splitlines()]
    assert trace[-1]["status"] == "error"


def test_rating_rejects_unknown_label():
    with pytest.raises(ValidationError):
        rs.Rating(rationale="r", **{d: "Maybe" for d in REPLY_DIMENSIONS})


def test_reference_solution_sent_only_when_prompt_asks():
    inp = rs.Input(**DIALOGUE, reference_solution="12 eggs in all")
    assert "<reference_solution>" not in rs.message(inp, with_reference=False)
    assert "12 eggs in all" in rs.message(inp, with_reference=True)
    assert "<reference_solution>" not in rs.message(rs.Input(**DIALOGUE), with_reference=True)
    assert rs.uses_reference("You may also get a correct Reference solution.") and not rs.uses_reference("Rate it.")
