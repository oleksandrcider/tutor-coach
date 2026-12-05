"""Feedback generator v1 (template): verdict wording, not-graded reasons, verbatim sources; eval checker bites."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from evals import feedback_generator as fe
from tutor_coach.components import explanation_grader as eg
from tutor_coach.components import feedback_generator as fg
from tutor_coach.components import step_grader as sg
from tutor_coach.taxonomy import ExplanationVerdict, NotGraded

DRILL = {"drill_id": "d_1", "steps": ["a = 1", "b = 2", "c = 5", "d = 6"], "accepted_step": 2,
         "teacher_steps": [1, 2, 2], "n_teachers": 3, "teacher_descriptions": ["should be 3", "added wrong"],
         "reference_solution": "a = 1\nb = 2\nc = 3\n 3", "reference_answer": "3"}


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
    out = fg.run(feedback(2, grade(verdict)))
    assert out.explanation_verdict == verdict and out.explanation_not_graded is None
    assert fg.EXPLANATION_TEXT[verdict] in out.text and "Right step. You picked step 2; 2 of 3" in out.text
    assert '- "should be 3"' in out.text and '- "added wrong"' in out.text


def test_minority_step_is_flagged_and_explanation_not_graded():
    out = fg.run(feedback(1, grade(ExplanationVerdict.same)))
    assert out.explanation_verdict is None and out.explanation_not_graded == NotGraded.step_wrong
    assert "1 of 3 teachers also picked step 1" in out.text and 'Step 2: "c = 5"' in out.text
    assert not any(v in out.text for v in fg.EXPLANATION_TEXT.values())


def test_no_descriptions_and_grader_error():
    out = fg.run(feedback(2, None, drill={**DRILL, "teacher_descriptions": []}))
    assert out.explanation_not_graded == NotGraded.no_descriptions and "What the teachers wrote" not in out.text
    out = fg.run(feedback(2, grade(None, error="invalid output twice")))
    assert out.explanation_not_graded == NotGraded.grader_error


def test_solution_is_verbatim_without_duplicate_answer():
    out = fg.run(feedback(3))
    assert out.sections[-1].lines == ["a = 1", "b = 2", "c = 3", "Answer: 3"]
    assert "later than the teachers' step" in out.text


def test_eval_checker_catches_wrong_feedback():
    inp = feedback(2, grade(ExplanationVerdict.different))
    out = fg.run(inp)
    claims, consistent = fe.check(inp, out)
    assert all(claims) and consistent
    bad = out.model_copy(update={"text": out.text.replace("2 of 3", "3 of 3").replace("added wrong", "added right")})
    claims, _ = fe.check(inp, bad)
    assert sum(not c for c in claims) == 2
    flipped = out.model_copy(update={"text": out.text.replace(fg.EXPLANATION_TEXT[ExplanationVerdict.different],
                                                              fg.EXPLANATION_TEXT[ExplanationVerdict.same])})
    assert not fe.check(inp, flipped)[1]
