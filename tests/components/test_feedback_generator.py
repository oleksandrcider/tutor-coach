"""Feedback generator: template v1 (verdict wording, not-graded reasons, verbatim sources; eval checker bites)
and the LLM version (mocked LLM: inputs sent, verdict fields copied by code, explicit error), plus its judges."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from evals import feedback_generator as fe
from evals import feedback_judges as fj
from evals import feedback_judges_calibration as fc
from tutor_coach.components import explanation_grader as eg
from tutor_coach.components import feedback_generator as fg
from tutor_coach.components import reply_scorer as rs
from tutor_coach.components import step_grader as sg
from tutor_coach.llm import CallResult, LLMError
from tutor_coach.taxonomy import READ_NOT_GRADED, REPLY_DIMENSIONS, ExplanationVerdict, NotGraded

DRILL = {"drill_id": "d_1", "steps": ["a = 1", "b = 2", "c = 5", "d = 6"], "accepted_step": 2,
         "teacher_steps": [1, 2, 2], "n_teachers": 3, "teacher_descriptions": ["should be 3", "added wrong"],
         "reference_solution": "a = 1\nb = 2\nc = 3\n 3", "reference_answer": "3", "problem": "find c",
         "group_id": "g_1"}
LLM = "feedback_generator/v1"


def grade(verdict, error=None):
    return eg.Output(item_id="x", verdict=verdict, rationale="r", error=error, model="m", prompt_version="p")


def feedback(step, explanation=None, drill=DRILL, text="c should be 3"):
    s = sg.run(sg.Input(drill=drill, tutor_step=step))
    return fg.Input(drill=drill, step=s, tutor_explanation=text, explanation=explanation)


def test_step_from_another_drill_is_rejected():
    s = sg.run(sg.Input(drill={**DRILL, "accepted_step": 1, "teacher_steps": [1, 1, 2]}, tutor_step=1))
    with pytest.raises(ValidationError):
        fg.Input(drill=DRILL, step=s, tutor_explanation="x")


@pytest.mark.parametrize("verdict", list(ExplanationVerdict))
def test_correct_step_states_the_explanation_verdict(verdict):
    out = fg.run_template(feedback(2, grade(verdict)))
    assert out.explanation_verdict == verdict and out.explanation_not_graded is None
    assert fg.EXPLANATION_TEXT[verdict] in out.text and "Right step. You picked step 2; 2 of 3" in out.text
    assert '- "should be 3"' in out.text and '- "added wrong"' in out.text


def test_minority_step_is_flagged_and_explanation_not_graded():
    out = fg.run_template(feedback(1, grade(ExplanationVerdict.same)))
    assert out.explanation_verdict is None and out.explanation_not_graded == NotGraded.step_wrong
    assert "1 of 3 teachers also picked step 1" in out.text and 'Step 2: "c = 5"' in out.text
    assert not any(v in out.text for v in fg.EXPLANATION_TEXT.values())


def test_no_descriptions_and_grader_error():
    out = fg.run_template(feedback(2, None, drill={**DRILL, "teacher_descriptions": []}))
    assert out.explanation_not_graded == NotGraded.no_descriptions and "What the teachers wrote" not in out.text
    out = fg.run_template(feedback(2, grade(None, error="invalid output twice")))
    assert out.explanation_not_graded == NotGraded.grader_error


def test_solution_is_verbatim_without_duplicate_answer():
    out = fg.run_template(feedback(3))
    assert out.sections[-1].lines == ["a = 1", "b = 2", "c = 3", "Answer: 3"]
    assert "later than the teachers' step" in out.text


def test_eval_checker_catches_wrong_feedback():
    inp = feedback(2, grade(ExplanationVerdict.different))
    out = fg.run_template(inp)
    claims, consistent = fe.check(inp, out)
    assert all(claims) and consistent
    bad = out.model_copy(update={"text": out.text.replace("2 of 3", "3 of 3").replace("added wrong", "added right")})
    claims, _ = fe.check(inp, bad)
    assert sum(not c for c in claims) == 2
    flipped = out.model_copy(update={"text": out.text.replace(fg.EXPLANATION_TEXT[ExplanationVerdict.different],
                                                              fg.EXPLANATION_TEXT[ExplanationVerdict.same])})
    assert not fe.check(inp, flipped)[1]


def rating(**labels):
    full = {d: "Yes" for d in REPLY_DIMENSIONS} | labels
    return rs.Output(item_id="r", labels=full, rationale="gives the answer", model="m", prompt_version="p")


def fake_llm(seen, text="You found the right step."):
    def fake(**kw):
        seen.update(kw)
        return CallResult(kw["output_model"](text=text), kw["model"], kw["prompt_version"], 100, 20, 0.001, cached=False)
    return fake


def test_llm_version_sends_sources_and_copies_verdicts(monkeypatch):
    seen = {}
    monkeypatch.setattr(fg, "structured_call", fake_llm(seen))
    inp = feedback(2, grade(ExplanationVerdict.different)).model_copy(
        update={"tutor_reply": "c is 3", "reply": rating(Actionability="No")})
    out = fg.run(inp, version=LLM, model="m")
    assert out.text == "You found the right step." and out.version == LLM and out.error is None and not out.sections
    assert out.explanation_verdict == ExplanationVerdict.different and out.reply_labels["Actionability"] == "No"
    user = seen["user"]
    assert "Step: correct" in user and "Explanation: different. Grader's reason: r" in user
    assert "step 1: 1, step 2: 2" in user and "- added wrong" in user and "Reply to the student: c is 3" in user
    assert "Actionability: No" in user and "Scorer's reason: gives the answer" in user


def test_llm_version_leaves_out_an_unscored_reply_and_names_why_not_graded(monkeypatch):
    seen = {}
    monkeypatch.setattr(fg, "structured_call", fake_llm(seen))
    out = fg.run(feedback(1).model_copy(update={"tutor_reply": "try again"}), version=LLM, model="m")
    assert out.explanation_not_graded == NotGraded.step_wrong and out.reply_labels is None
    assert "try again" not in seen["user"] and "Reply:" not in seen["user"]
    assert f"not graded ({fg.NOT_GRADED_REASON[NotGraded.step_wrong]})" in seen["user"]


def test_llm_failure_is_an_explicit_error(monkeypatch):
    def fail(**kw):
        raise LLMError("invalid output after retry")
    monkeypatch.setattr(fg, "structured_call", fail)
    out = fg.run(feedback(2, grade(ExplanationVerdict.same)), version=LLM, model="m")
    assert out.text == "" and "invalid output" in out.error and out.explanation_verdict == ExplanationVerdict.same


def test_empty_text_is_rejected():
    with pytest.raises(ValidationError):
        fg.Feedback(text="")


def test_expected_reading_criticises_only_no():
    inp = feedback(2, grade(ExplanationVerdict.same)).model_copy(
        update={"tutor_reply": "x", "reply": rating(Actionability="No", Mistake_Location="To some extent")})
    e = fj.expected_reading(inp)
    assert e["step"] == "correct" and e["explanation"] == "same"
    assert e["Actionability"] is True and e["Mistake_Location"] is False
    e = fj.expected_reading(feedback(1))
    assert e["explanation"] == READ_NOT_GRADED and not any(e[d] for d in REPLY_DIMENSIONS)
    assert fe.mismatches(e, e | {"step": "correct"}) == ["step"]


def test_reader_rejects_labels_outside_the_taxonomy():
    with pytest.raises(ValidationError):
        fj.Reading(step="maybe", explanation="same", **{d: False for d in REPLY_DIMENSIONS})


@pytest.mark.parametrize("kind", fc.KINDS)
def test_injected_errors_change_the_text_once(kind):
    inp = feedback(2, grade(ExplanationVerdict.same))
    text = fc.base_text(inp)
    bad = fc.inject(kind, inp, text, "note from another drill")
    assert bad and bad != text
    old, new = set(text.splitlines()), set(bad.splitlines())
    assert len(new - old) == 1


def test_injection_that_does_not_apply_is_skipped():
    inp = feedback(1)      # step wrong: no explanation verdict to flip
    assert fc.inject("flipped_verdict", inp, fc.base_text(inp), "x") is None
