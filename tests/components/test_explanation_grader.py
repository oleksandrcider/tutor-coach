"""Explanation grader: contract, happy path and malformed output with a mocked LLM."""

from __future__ import annotations

import json

import pytest
from pydantic import ValidationError

from tutor_coach import tracing
from tutor_coach.components import explanation_grader as eg
from tutor_coach.llm import CallResult, LLMError
from tutor_coach.taxonomy import ExplanationVerdict

ITEM = {"item_id": "x_1", "problem": "p", "steps": ["a", "b"], "accepted_step": 1,
        "explanation": "added 10 twice", "references": ["counted the 10 new vampires twice"]}


def test_contract_needs_a_reference():
    with pytest.raises(ValidationError):
        eg.Input(**{**ITEM, "references": []})


def test_labels_come_from_taxonomy():
    assert eg.LABELS == [v.value for v in ExplanationVerdict]


def test_happy_path(monkeypatch):
    seen = {}

    def fake(**kw):
        seen.update(kw)
        out = kw["output_model"](rationale="same mistake", verdict="same")
        return CallResult(out, kw["model"], kw["prompt_version"], 100, 20, 0.001, cached=False)

    monkeypatch.setattr(eg, "structured_call", fake)
    out = eg.run(eg.Input(**ITEM), model="m", prompt_version="explanation_grader/v1")
    assert out.verdict == ExplanationVerdict.same and out.error is None and out.model == "m"
    assert "{labels}" not in seen["system"] and all(lab in seen["system"] for lab in eg.LABELS)
    assert "counted the 10 new vampires twice" in seen["user"] and "Step 1" in seen["user"]


def test_invalid_output_returns_explicit_error(monkeypatch):
    def fail(**kw):
        raise LLMError("invalid output after retry: bad verdict")

    monkeypatch.setattr(eg, "structured_call", fail)
    out = eg.run(eg.Input(**ITEM), model="m", prompt_version="explanation_grader/v1")
    assert out.verdict is None and "invalid output" in out.error
    trace = [json.loads(x) for x in next(tracing.TRACE_DIR.glob("*.jsonl")).read_text().splitlines()]
    assert trace[-1]["status"] == "error"


def test_judgement_rejects_unknown_label():
    with pytest.raises(ValidationError):
        eg.Judgement(rationale="r", verdict="maybe")


def test_reference_solution_is_sent_only_when_the_prompt_asks_for_it():
    inp = eg.Input(**ITEM, reference_solution="12 + 3 = 15")
    assert "Reference solution" not in eg.message(inp, eg.uses_reference(eg.load_prompt("explanation_grader/v4")))
    assert "12 + 3 = 15" in eg.message(inp, eg.uses_reference(eg.load_prompt("explanation_grader/v6")))


def test_prompt_needing_a_reference_solution_fails_explicitly_without_one():
    out = eg.run(eg.Input(**ITEM), model="m", prompt_version="explanation_grader/v6")
    assert out.verdict is None and "reference solution" in out.error
