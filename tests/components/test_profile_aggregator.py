"""Profile aggregator: k-occurrence rule, rate above the overall rate, ranking, "none", evidence from feedback."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from tutor_coach.components import feedback_generator as fg
from tutor_coach.components import profile_aggregator as pa
from tutor_coach.taxonomy import NO_WEAKNESS, ExplanationVerdict, NotGraded, StepVerdict

M, X = pa.MISSES, pa.MISEXPLAINS


def drills(spec: list[tuple[bool, bool | None]]) -> list[pa.DrillEvidence]:
    return [pa.DrillEvidence(drill_id=f"d{i}", shown={M: m, X: x}) for i, (m, x) in enumerate(spec)]


def profile(spec, **kw) -> pa.Output:
    kw.setdefault("margin", 0.0)       # rule tests use margin 0; the tuned margin lives in config (DM-6)
    return pa.run(pa.Input(tutor_id="t", drills=drills(spec), **kw))


def test_misses_reported_when_frequent_and_above_overall():
    # 6 of 20 steps wrong; of 14 graded explanations 1 different -> overall 7/34
    spec = [(True, None)] * 6 + [(False, False)] * 13 + [(False, True)]
    out = profile(spec)
    assert out.top_weakness == M and out.overall_rate == round(7 / 34, 3)
    top = out.weaknesses[0]
    assert (top.occurrences, top.opportunities, top.drill_ids[:2]) == (6, 20, ["d0", "d1"])
    assert not next(s for s in out.weaknesses if s.weakness == X).reported


def test_fewer_than_k_occurrences_is_not_reported():
    spec = [(True, None)] * 2 + [(False, False)] * 18
    out = profile(spec)
    assert out.top_weakness == NO_WEAKNESS and "at least 3 drills" in out.rationale


def test_uniform_errors_give_no_dominant_weakness():
    spec = [(True, None)] * 5 + [(False, True)] * 5 + [(False, False)] * 5 + [(True, None)] * 5   # 50% / 50%
    assert profile(spec).top_weakness == NO_WEAKNESS


def test_ranking_by_rate_and_margin():
    spec = [(True, None)] * 4 + [(False, True)] * 6 + [(False, False)] * 2 + [(True, None)] * 0
    out = profile(spec)            # misses 4/12 = 33%, misexplains 6/8 = 75%, overall 10/20 = 50%
    assert out.top_weakness == X and [s.weakness for s in out.weaknesses if s.reported] == [X]
    assert profile(spec, margin=0.3).top_weakness == NO_WEAKNESS


def test_empty_and_inapplicable():
    out = profile([])
    assert out.top_weakness == NO_WEAKNESS and out.overall_rate is None
    assert all(s.rate is None for s in out.weaknesses)


def test_contract():
    with pytest.raises(ValidationError):
        pa.DrillEvidence(drill_id="d", shown={"made_up": True})
    with pytest.raises(ValidationError):
        pa.Input(tutor_id="t", drills=drills([(True, None)]) * 2)


@pytest.mark.parametrize(("step", "expl", "not_graded", "expected"), [
    (StepVerdict.correct, ExplanationVerdict.same, None, {M: False, X: False}),
    (StepVerdict.correct, ExplanationVerdict.different, None, {M: False, X: True}),
    (StepVerdict.correct, None, NotGraded.no_descriptions, {M: False, X: None}),
    (StepVerdict.wrong, None, NotGraded.step_wrong, {M: True, X: None}),
])
def test_evidence_from_feedback(step, expl, not_graded, expected):
    fb = fg.Output(drill_id="d", step_verdict=step, explanation_verdict=expl, explanation_not_graded=not_graded,
                   sections=[], text="")
    assert pa.diagnosis_evidence(fb).shown == expected


def test_reply_shown_maps_no_to_the_dimension_weakness():
    from tutor_coach.taxonomy import REPLY_DIMENSIONS, REPLY_WEAKNESSES
    labels = dict(zip(REPLY_DIMENSIONS, ["No", "To some extent", "Yes", "No"], strict=True))
    assert pa.reply_shown(labels) == dict(zip(REPLY_WEAKNESSES, [True, False, False, True], strict=True))
    assert pa.reply_shown(None) == dict.fromkeys(REPLY_WEAKNESSES)


def test_reply_weakness_reported_from_replies_only():
    from tutor_coach.taxonomy import REPLY_DIMENSIONS
    weak = dict(zip(REPLY_DIMENSIONS, ["Yes", "No", "Yes", "Yes"], strict=True))
    fine = dict.fromkeys(REPLY_DIMENSIONS, "Yes")
    ds = [pa.DrillEvidence(drill_id=f"r{i}", shown=pa.reply_shown(weak if i < 4 else fine)) for i in range(10)]
    out = pa.run(pa.Input(tutor_id="t", drills=ds, margin=0.0))
    assert out.top_weakness == pa.REPLY_WEAKNESS_OF["Mistake_Location"] and out.weaknesses[0].occurrences == 4
