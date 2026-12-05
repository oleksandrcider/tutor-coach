"""Step grader: contract, exact majority rule (D-6), minority flag."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from tutor_coach.components import step_grader as sg
from tutor_coach.taxonomy import StepVerdict

DRILL = {"drill_id": "d_1", "steps": ["a", "b", "c", "d", "e"], "accepted_step": 2,
         "teacher_steps": [1, 2, 2, 2], "n_teachers": 4}


def test_out_of_range_step_is_rejected():
    with pytest.raises(ValidationError):
        sg.Input(drill=DRILL, tutor_step=5)
    with pytest.raises(ValidationError):
        sg.Input(drill=DRILL, tutor_step=-1)


def test_majority_step_is_correct():
    out = sg.run(sg.Input(drill=DRILL, tutor_step=2))
    assert out.verdict == StepVerdict.correct and out.distance == 0 and not out.matches_minority_teacher
    assert "3 of 4" in out.rationale


def test_minority_step_is_wrong_but_flagged():
    out = sg.run(sg.Input(drill=DRILL, tutor_step=1))
    assert out.verdict == StepVerdict.wrong and out.matches_minority_teacher and out.distance == -1


def test_step_no_teacher_chose():
    out = sg.run(sg.Input(drill=DRILL, tutor_step=4))
    assert out.verdict == StepVerdict.wrong and not out.matches_minority_teacher and out.distance == 2
