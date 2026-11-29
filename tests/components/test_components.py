"""Unit tests for the S1 components (contracts, rules, mocked LLM)."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from tutor_coach.components import drill_selector, error_grader, profile_aggregator, reasoning_parser
from tutor_coach.llm import CallResult, LLMError


# --- drill_selector ---------------------------------------------------------------------------
def _pool(n_per_type=10):
    types = ["guess", "misinterpret", "careless", "right-idea"]
    return [drill_selector.DrillItem(conv_id=f"{t}_{i}", primary_error_type=t) for t in types for i in range(n_per_type)]


def test_drill_selector_is_stratified_and_deterministic():
    inp = drill_selector.Input(assessment_id="a", pool=_pool(), n_drills=20, seed=7)
    out1, out2 = drill_selector.run(inp), drill_selector.run(inp)
    assert out1.conv_ids == out2.conv_ids and len(set(out1.conv_ids)) == 20
    assert out1.per_type == {"guess": 5, "misinterpret": 5, "careless": 5, "right-idea": 5}


def test_drill_selector_reports_shortfall_and_fills_up():
    pool = [d for d in _pool() if not (d.primary_error_type == "careless" and int(d.conv_id.split("_")[1]) >= 2)]
    out = drill_selector.run(drill_selector.Input(assessment_id="a", pool=pool, n_drills=20, seed=1))
    assert out.shortfall == {"careless": 3} and len(out.conv_ids) == 20


def test_drill_selector_rejects_unknown_label():
    with pytest.raises(ValidationError):
        drill_selector.DrillItem(conv_id="x", primary_error_type="diagnose")


# --- error_grader -----------------------------------------------------------------------------
@pytest.mark.parametrize(("parsed", "acceptable", "verdict"), [
    ("guess", ["guess"], "correct"),
    ("right-idea", ["guess", "right-idea"], "correct"),   # contested item: either expert counts
    ("careless", ["guess"], "wrong"),
    ("unclear", ["guess"], "unclear"),
    (None, ["guess"], "unclear"),
])
def test_error_grader(parsed, acceptable, verdict):
    out = error_grader.run(error_grader.Input(conv_id="c", parsed_error_type=parsed, acceptable_error_types=acceptable))
    assert out.verdict == verdict and out.rationale


# --- profile_aggregator -----------------------------------------------------------------------
def _drills(wrong_by_type: dict[str, int], per_type: int = 5, unclear: int = 0):
    drills = []
    for t in ["guess", "misinterpret", "careless", "right-idea"]:
        for i in range(per_type):
            v = "wrong" if i < wrong_by_type.get(t, 0) else "correct"
            drills.append(profile_aggregator.GradedDrill(conv_id=f"{t}{i}", true_error_type=t, verdict=v,
                                                         tutor_why=f"why {t}{i}"))
    drills += [profile_aggregator.GradedDrill(conv_id=f"u{i}", true_error_type="guess", verdict="unclear")
               for i in range(unclear)]
    return profile_aggregator.Input(tutor_id="t", drills=drills)


def test_profile_top_weakness_with_evidence():
    out = profile_aggregator.run(_drills({"careless": 4, "guess": 1}))
    assert out.top_weakness == "misdiagnoses:careless"
    assert out.ranked[0].wrong == 4 and len(out.ranked[0].evidence) == 4
    assert out.overall_error_rate == 0.25


def test_profile_below_k_is_none():
    assert profile_aggregator.run(_drills({"careless": 2, "guess": 2})).top_weakness == "none"


def test_profile_tie_is_none():
    assert profile_aggregator.run(_drills({"careless": 3, "guess": 3})).top_weakness == "none"


def test_profile_ignores_unclear_in_rates():
    out = profile_aggregator.run(_drills({"misinterpret": 3}, unclear=2))
    assert out.top_weakness == "misdiagnoses:misinterpret" and out.unclear == 2


# --- reasoning_parser (LLM mocked) --------------------------------------------------------------
def _parser_input():
    return reasoning_parser.Input(answer_id="a1", lesson_topic="3.4B.Rounding",
                                  history=[{"speaker": "tutor", "text": "Round 2,458"}, {"speaker": "student", "text": "2,400"}],
                                  mistake="Rounded down", why="They rushed and dropped a digit.")


def test_reasoning_parser_happy_path(monkeypatch):
    def fake_call(**kw):
        assert "They rushed" in kw["user"] and kw["prompt_version"] == reasoning_parser.PROMPT_VERSION
        return CallResult(reasoning_parser.LLMOutput(rationale="tutor says they rushed", error_type="careless"),
                          "claude-sonnet-5-5", kw["prompt_version"], 100, 20, 0.001, cached=False)
    monkeypatch.setattr(reasoning_parser, "structured_call", fake_call)
    out = reasoning_parser.run(_parser_input(), model="claude-sonnet-5-5")
    assert out.error_type == "careless" and out.error is None and out.prompt_version == reasoning_parser.PROMPT_VERSION


def test_reasoning_parser_prompt_version_override(monkeypatch):
    seen = {}

    def fake_call(**kw):
        seen["pv"] = kw["prompt_version"]
        return CallResult(reasoning_parser.LLMOutput(rationale="r", error_type="guess"),
                          "claude-sonnet-5-5", kw["prompt_version"], 1, 1, 0.0, cached=True)
    monkeypatch.setattr(reasoning_parser, "structured_call", fake_call)
    out = reasoning_parser.run(_parser_input(), model="claude-sonnet-5-5", prompt_version="reasoning_parser/v2")
    assert seen["pv"] == out.prompt_version == "reasoning_parser/v2"


def test_reasoning_parser_invalid_output_is_explicit_error(monkeypatch):
    def failing_call(**kw):
        raise LLMError("invalid output after retry")
    monkeypatch.setattr(reasoning_parser, "structured_call", failing_call)
    out = reasoning_parser.run(_parser_input(), model="claude-sonnet-5-5")
    assert out.error_type is None and "invalid output" in out.error


def test_reasoning_parser_schema_rejects_unknown_label():
    with pytest.raises(ValidationError):
        reasoning_parser.LLMOutput(rationale="x", error_type="diagnose")
