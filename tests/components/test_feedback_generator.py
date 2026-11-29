"""Unit tests for feedback_generator: template baseline, verdict headline, mocked LLM, failure fallback."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from tutor_coach.components import feedback_generator as fg
from tutor_coach.llm import CallResult, LLMError
from tutor_coach.taxonomy import ERROR_DESCRIPTIONS


def _inp(parsed="careless", verdict="wrong", experts=(("misinterpret", "Read the question again."),)):
    return fg.Input(answer_id="P01:c1", lesson_topic="3.4B.Rounding",
                    history=[{"speaker": "tutor", "text": "Round 2,458"}, {"speaker": "student", "text": "2,400"}],
                    mistake="Rounded down", why="They rushed.", parsed_error_type=parsed, verdict=verdict,
                    experts=[fg.ExpertDecision(error_type=t, expert_reply=r) for t, r in experts])


@pytest.mark.parametrize("verdict", ["correct", "wrong", "unclear"])
def test_template_headline_follows_verdict(verdict):
    parsed = {"correct": "misinterpret", "wrong": "careless", "unclear": "unclear"}[verdict]
    out = fg.template(_inp(parsed=parsed, verdict=verdict))
    assert out.headline == fg.HEADLINES[verdict] and out.method == "template" and out.model is None
    assert ERROR_DESCRIPTIONS["misinterpret"] in out.feedback


def test_template_shows_reply_of_expert_the_tutor_agreed_with():
    inp = _inp(parsed="careless", verdict="correct", experts=(("guess", "A"), ("careless", "B")))
    out = fg.template(inp)
    assert out.expert_reply == "B" and out.expert_error_types == ["guess", "careless"]
    assert ERROR_DESCRIPTIONS["guess"] in out.feedback   # the other expert's view is mentioned


def test_run_happy_path_keeps_deterministic_parts(monkeypatch):
    def fake_call(**kw):
        assert "Verdict: wrong" in kw["user"] and kw["prompt_version"] == fg.PROMPT_VERSION
        return CallResult(fg.LLMOutput(feedback="LLM text"), "claude-haiku-5-5", kw["prompt_version"], 10, 5, 0.0,
                          cached=False)
    monkeypatch.setattr(fg, "structured_call", fake_call)
    out = fg.run(_inp(), model="claude-haiku-5-5")
    assert out.feedback == "LLM text" and out.method == "llm" and out.headline == fg.HEADLINES["wrong"]
    assert out.expert_reply == "Read the question again." and out.prompt_version == fg.PROMPT_VERSION


def test_run_failure_returns_template_with_explicit_error(monkeypatch):
    def failing(**kw):
        raise LLMError("invalid output after retry")
    monkeypatch.setattr(fg, "structured_call", failing)
    out = fg.run(_inp(), model="claude-haiku-5-5")
    assert out.method == "template" and "invalid output" in out.error and out.feedback == fg.template(_inp()).feedback


def test_input_requires_an_expert_and_known_labels():
    with pytest.raises(ValidationError):
        _inp(experts=())
    with pytest.raises(ValidationError):
        fg.ExpertDecision(error_type="diagnose", expert_reply="x")
