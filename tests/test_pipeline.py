"""Pipeline: routing (explanation graded only on the teachers' step; reply scored when written), one trace per
run, profile at the end."""

from __future__ import annotations

import json

import pytest

from tutor_coach import pipeline, tracing
from tutor_coach.components import explanation_grader as eg
from tutor_coach.components import reply_scorer as rs
from tutor_coach.taxonomy import (
    NO_WEAKNESS,
    REPLY_DIMENSIONS,
    REPLY_WEAKNESSES,
    ExplanationVerdict,
    ReplyLabel,
)

NO_REPLY = dict.fromkeys(REPLY_WEAKNESSES)

DRILL = {"drill_id": "d_1", "problem": "p", "steps": ["a", "b", "c"], "accepted_step": 1,
         "teacher_steps": [1, 1, 2], "n_teachers": 3, "teacher_descriptions": ["b is wrong"],
         "reference_solution": "x\n 4", "reference_answer": "4"}


@pytest.fixture
def graded(monkeypatch, tmp_path):
    calls = []

    def fake(inp, model=None, prompt_version=None):
        calls.append(inp.explanation)
        with tracing.span("explanation_grader", inp.item_id, model="m"):
            return eg.Output(item_id=inp.item_id, verdict=ExplanationVerdict.different, rationale="r", model="m",
                             prompt_version="p")

    monkeypatch.setattr(eg, "run", fake)
    monkeypatch.setattr(tracing, "TRACE_DIR", tmp_path)
    monkeypatch.setattr(tracing, "langfuse_client", lambda: None)
    return calls, tmp_path


def test_explanation_graded_only_on_the_teachers_step(graded):
    calls, _ = graded
    r = pipeline.run_drill(DRILL, pipeline.Answer(drill_id="d_1", step=1, explanation="vague"))
    assert calls == ["vague"] and r.evidence.shown == {"misses_mistake": False, "misexplains_mistake": True} | NO_REPLY
    r = pipeline.run_drill(DRILL, pipeline.Answer(drill_id="d_1", step=2, explanation="other"))
    assert calls == ["vague"] and r.explanation is None
    assert r.evidence.shown == {"misses_mistake": True, "misexplains_mistake": None} | NO_REPLY


def test_reply_scored_in_drill_framing_and_feeds_feedback_and_profile(graded, monkeypatch):
    seen = []
    labels = dict(zip(REPLY_DIMENSIONS, [ReplyLabel.Yes, ReplyLabel.No, ReplyLabel.To_some_extent, ReplyLabel.No],
                      strict=True))

    def fake(inp, model=None, prompt_version=None, effort=None, repeat=0):
        seen.append(inp)
        return rs.Output(item_id=inp.item_id, labels=labels, rationale="r", model="m", prompt_version="p")

    monkeypatch.setattr(rs, "run", fake)
    r = pipeline.run_drill(DRILL, pipeline.Answer(drill_id="d_1", step=1, explanation="e", reply="  Check step 1. "))
    assert seen[0].dialogue is None and seen[0].steps == DRILL["steps"] and seen[0].reply == "Check step 1."
    assert r.reply.labels == labels and r.feedback.reply_labels == labels
    assert [r.evidence.shown[w] for w in REPLY_WEAKNESSES] == [False, True, False, True]
    blank = pipeline.run_drill(DRILL, pipeline.Answer(drill_id="d_1", step=1, explanation="e", reply="  "))
    assert len(seen) == 1 and blank.reply is None


def test_one_trace_per_assessment(graded):
    _, traces = graded
    drills = [{**DRILL, "drill_id": f"d_{i}"} for i in range(5)]       # k = 5 (D-20): 5 drills to report one
    answers = [pipeline.Answer(drill_id=f"d_{i}", step=1, explanation="e") for i in range(5)]
    _, profile = pipeline.run_assessment("t1", drills, answers)
    assert profile.top_weakness == "misexplains_mistake" and profile.top_weakness != NO_WEAKNESS
    rows = [json.loads(x) for f in traces.iterdir() for x in f.read_text().splitlines()]
    assert len({r["trace_id"] for r in rows}) == 1
    root = next(r for r in rows if r["component"] == "assessment")
    assert root["parent_id"] is None
    drill_spans = [r for r in rows if r["component"] == "drill"]
    assert len(drill_spans) == 5 and all(r["parent_id"] == root["span_id"] for r in drill_spans)
    graders = [r for r in rows if r["component"] == "explanation_grader"]
    assert {r["parent_id"] for r in graders} == {r["span_id"] for r in drill_spans}


def test_mismatched_answer_is_rejected(graded):
    with pytest.raises(ValueError):
        pipeline.run_drill(DRILL, pipeline.Answer(drill_id="d_2", step=1, explanation="e"))
