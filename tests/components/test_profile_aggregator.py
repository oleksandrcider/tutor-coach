"""Profile aggregator (D-21, D-23, D-24): needs_work on the rate, fine on the 95% interval vs the bar, ranking, "none",
evidence from feedback."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from tutor_coach.components import feedback_generator as fg
from tutor_coach.components import profile_aggregator as pa
from tutor_coach.taxonomy import NO_WEAKNESS, ExplanationVerdict, NotGraded, ProfileFlag, StepVerdict

M, X = pa.MISSES, pa.MISEXPLAINS


def drills(spec: list[tuple[bool, bool | None]]) -> list[pa.DrillEvidence]:
    return [pa.DrillEvidence(drill_id=f"d{i}", shown={M: m, X: x}) for i, (m, x) in enumerate(spec)]


def profile(spec, **kw) -> pa.Output:
    return pa.run(pa.Input(tutor_id="t", drills=drills(spec), **kw))


def test_misses_flagged_needs_work_when_rate_reaches_needs_work_rate():
    # 12 of 20 steps wrong: 60% >= 40%; of 8 graded explanations 1 different: 12.5%, interval 2-47% contains the 40% bar
    spec = [(True, None)] * 12 + [(False, False)] * 7 + [(False, True)]
    out = profile(spec)
    assert out.top_weakness == M and (out.bar, out.needs_work_rate) == (0.4, 0.4) and out.overall_rate == round(13 / 28, 3)
    top = out.weaknesses[0]
    assert (top.occurrences, top.opportunities, top.drill_ids[:2], top.flag) == (12, 20, ["d0", "d1"], ProfileFlag.needs_work)
    assert top.ci95 == (0.387, 0.781) and "at or above 40% and in at least 3 drills" in out.rationale
    other = next(s for s in out.weaknesses if s.weakness == X)
    assert other.flag == ProfileFlag.not_enough_evidence and not other.reported
    assert "Not enough evidence yet for 1 weakness" in out.rationale


def test_low_rate_is_fine_and_borderline_is_not_enough_evidence():
    out = profile([(False, False)] * 20)                        # 0 of 20: interval 0-16% < 40%
    assert out.top_weakness == NO_WEAKNESS and all(s.flag == ProfileFlag.fine for s in out.weaknesses if s.rate is not None)
    out = profile([(True, None)] * 6 + [(False, False)] * 14)   # 30%: below 40%, the interval contains the bar
    assert out.top_weakness == NO_WEAKNESS and out.weaknesses[0].flag == ProfileFlag.not_enough_evidence


def test_fine_needs_the_whole_interval_below_the_bar():
    """D-24 (bar 40%, was 30%): 3 of 20 (interval 5-36%) is fine; 4 of 20 (8-42%) is not enough evidence."""
    flag_of = lambda k: profile([(True, None)] * k + [(False, False)] * (20 - k)).weaknesses[0].flag
    assert (flag_of(3), flag_of(4)) == (ProfileFlag.fine, ProfileFlag.not_enough_evidence)


def test_needs_work_starts_at_the_needs_work_rate():
    """D-23: 8 of 20 (40%) is needs_work though its interval (22-61%) contains the bar; 7 of 20 (35%) is not."""
    at = profile([(True, None)] * 8 + [(False, False)] * 12)
    assert at.top_weakness == M and at.weaknesses[0].flag == ProfileFlag.needs_work
    below = profile([(True, None)] * 7 + [(False, False)] * 13)
    assert below.top_weakness == NO_WEAKNESS and below.weaknesses[0].flag == ProfileFlag.not_enough_evidence
    assert "No weakness is at or above 40% in at least 3 drills" in below.rationale
    short = profile([(True, None)] * 2 + [(False, False)] * 3)  # 2 of 5 = 40%, but fewer than 3 drills
    assert short.top_weakness == NO_WEAKNESS and short.weaknesses[0].flag == ProfileFlag.not_enough_evidence
    assert profile([(True, None)] * 3 + [(False, False)] * 2).top_weakness == M           # 3 of 5
    assert profile([(True, None)]).top_weakness == NO_WEAKNESS                             # 1 of 1
    with pytest.raises(ValidationError):                        # a rate could be both needs_work and fine
        pa.Input(tutor_id="t", drills=[], bar=0.5, needs_work_rate=0.4)


def test_ranking_by_rate_and_bar_from_config():
    spec = [(True, None)] * 11 + [(False, True)] * 8 + [(False, False)] * 1
    out = profile(spec)            # misses 11/20 = 55%, misexplains 8/9 = 89%
    assert out.top_weakness == X and [s.weakness for s in out.weaknesses if s.reported] == [X, M]
    empty = pa.Input(tutor_id="t", drills=[])
    assert (empty.bar, empty.needs_work_rate, empty.min_occurrences) == (0.4, 0.4, 3)       # D-24, D-23
    high = profile(spec, needs_work_rate=0.6)  # misses' 55% is now below it
    assert [s.weakness for s in high.weaknesses if s.reported] == [X]


def test_wilson_interval():
    assert pa.wilson(0, 20) == (0.0, 0.161) and pa.wilson(5, 5) == (0.566, 1.0)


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
    ds = [pa.DrillEvidence(drill_id=f"r{i}", shown=pa.reply_shown(weak if i < 8 else fine)) for i in range(12)]
    out = pa.run(pa.Input(tutor_id="t", drills=ds))
    assert out.top_weakness == pa.REPLY_WEAKNESS_OF["Mistake_Location"] and out.weaknesses[0].occurrences == 8


def test_reply_shown_without_a_dimension_is_not_applicable():
    from tutor_coach.taxonomy import REPLY_WEAKNESSES
    shown = pa.reply_shown({"Mistake_Identification": "No"})       # other dimensions set aside (clean gold)
    assert shown == {REPLY_WEAKNESSES[0]: True} | dict.fromkeys(REPLY_WEAKNESSES[1:])
