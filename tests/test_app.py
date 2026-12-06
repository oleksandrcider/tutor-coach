"""Web app: storage, the assessment flow (start, answer, resume, finish -> profile) and the pages. LLM mocked."""

from __future__ import annotations

import json
import sqlite3

import pytest
from fastapi.testclient import TestClient

from tests.conftest import FEEDBACK_TEXT
from tutor_coach import tracing
from tutor_coach.app import service as svc_mod
from tutor_coach.app.service import Assessments, FlowError, load_pool
from tutor_coach.app.store import Store
from tutor_coach.app.web import create_app
from tutor_coach.components import explanation_grader as eg
from tutor_coach.components import reply_scorer as rs
from tutor_coach.taxonomy import REPLY_DIMENSIONS, ExplanationVerdict, ReplyLabel

RATIONALE = "RATIONALE-FOR-EXPERT-ONLY"
REPLY_RATIONALE = "REPLY-RATIONALE-FOR-EXPERT-ONLY"
POSITIONS = ["first", "middle", "late"]


def drill(i: int) -> dict:
    return {"drill_id": f"d_{i:02d}", "split": "dev", "error_position": POSITIONS[i % 3],
            "problem": f"Problem {i}: how many apples?", "steps": ["a = 1", "b = a + 2 = 4", "c = b * 2 = 8", "8"],
            "accepted_step": 1, "teacher_steps": [1, 1, 2], "n_teachers": 3,
            "teacher_descriptions": [f"teacher note {i}"], "student_explanation": "I added.",
            "reference_solution": "a = 1\nb = 3\n 6", "reference_answer": "6"}


POOL = {d["drill_id"]: d for d in map(drill, range(30))}


@pytest.fixture
def grader(monkeypatch):
    """Explanation grader stub: 'same' when the explanation mentions 'b', else 'different'."""
    calls = []

    def fake(inp, model=None, prompt_version=None):
        calls.append(inp.item_id)
        with tracing.span("explanation_grader", inp.item_id, model="m"):
            verdict = ExplanationVerdict.same if "b" in inp.explanation else ExplanationVerdict.different
            return eg.Output(item_id=inp.item_id, verdict=verdict, rationale=RATIONALE, model="m",
                             prompt_version="explanation_grader/test")

    def fake_reply(inp, model=None, prompt_version=None, effort=None, repeat=0):
        """Reply scorer stub: every dimension "No" when the reply says 'answer is', else "Yes"."""
        label = ReplyLabel.No if "answer is" in inp.reply else ReplyLabel.Yes
        with tracing.span("reply_scorer", inp.item_id, model="m"):
            return rs.Output(item_id=inp.item_id, labels=dict.fromkeys(REPLY_DIMENSIONS, label),
                             rationale=REPLY_RATIONALE, model="m", prompt_version="reply_scorer/test")

    monkeypatch.setattr(eg, "run", fake)
    monkeypatch.setattr(rs, "run", fake_reply)
    return calls


@pytest.fixture
def svc(tmp_path, grader):
    return Assessments(Store(tmp_path / "app.sqlite3"), POOL)


@pytest.fixture
def client(tmp_path, grader):
    return TestClient(create_app(Store(tmp_path / "app.sqlite3"), POOL))


# ---- storage -----------------------------------------------------------------------------------------------

def test_store_round_trip(tmp_path):
    s = Store(tmp_path / "x.sqlite3")
    s.upsert_tutor("olena", "Olena")
    s.upsert_tutor("olena", "Olena K")                 # same id: renamed, not duplicated
    assert [t["name"] for t in s.tutors()] == ["Olena K"]
    aid = s.create_assessment("olena", "dev", ["d_1", "d_2"], {"described": 2})
    a = s.assessment(aid)
    assert a["status"] == "in_progress" and a["drill_ids"] == ["d_1", "d_2"] and a["profile"] is None
    result = {"feedback": {"step_verdict": "correct", "explanation_verdict": "same", "explanation_not_graded": None},
              "evidence": {"drill_id": "d_1", "shown": {}}}
    s.save_drill(aid, "d_1", 0, 1, "expl", "reply", result)
    row = s.drills(aid)["d_1"]
    assert (row["step"], row["explanation"], row["reply"], row["result"]) == (1, "expl", "reply", result)
    assert row["reply_score"] is None                  # no reply scorer output in this result
    with pytest.raises(sqlite3.IntegrityError):
        s.save_drill(aid, "d_1", 0, 2, "again", "again", result)
    s.finish(aid, {"top_weakness": "none"})
    assert s.assessment(aid)["status"] == "finished" and s.assessment(aid)["profile"] == {"top_weakness": "none"}


def test_db_path_from_env(tmp_path, monkeypatch):
    monkeypatch.setenv("TUTOR_COACH_DB", str(tmp_path / "env.sqlite3"))
    assert Store().path == tmp_path / "env.sqlite3"


# ---- flow --------------------------------------------------------------------------------------------------

def test_start_resume_answer_finish(svc, grader):
    a = svc.start("Olena K", 5)
    assert a["tutor_id"] == "olena-k" and len(a["drill_ids"]) == 5 == len(set(a["drill_ids"]))
    assert svc.start("olena k", 20)["id"] == a["id"]          # unfinished -> resumed, whatever the length
    with pytest.raises(FlowError):
        svc.finish(a["id"])
    for pos in range(5):
        assert svc.next_position(a) == pos
        step = 1 if pos < 3 else 2                            # 2 wrong steps of 5
        r = svc.submit(a["id"], pos, step, "b is wrong" if pos else "vague", "Check step 1 again.")
        assert r.feedback.step_verdict.value == ("correct" if step == 1 else "wrong")
    assert svc.next_position(a) is None
    assert len(grader) == 3                                   # explanation graded only on the teachers' step
    profile = svc.finish(a["id"])
    assert svc.finish(a["id"]) == profile                     # idempotent
    stats = {w["weakness"]: w for w in profile["weaknesses"]}
    assert stats["misses_mistake"]["occurrences"] == 2 and stats["misses_mistake"]["opportunities"] == 5
    assert stats["misexplains_mistake"]["occurrences"] == 1 and stats["misexplains_mistake"]["opportunities"] == 3
    again = svc.start("Olena K", 5)                           # finished -> a new assessment with unseen drills
    assert again["id"] != a["id"] and not set(again["drill_ids"]) & set(a["drill_ids"])


def test_submit_rejects_bad_input_and_double_answers(svc):
    a = svc.start("t", 5)
    for step, expl, reply in [(9, "x", "y"), (1, " ", "y"), (1, "x", "")]:
        with pytest.raises(FlowError):
            svc.submit(a["id"], 0, step, expl, reply)
    svc.submit(a["id"], 0, 1, "b", "r")
    with pytest.raises(FlowError):
        svc.submit(a["id"], 0, 1, "b", "r")
    with pytest.raises(FlowError):
        svc.start("  ", 5)
    with pytest.raises(FlowError):
        svc.start("t2", 7)


def test_real_pool_is_dev_only_and_short_run_has_five_drills(tmp_path):
    pool = load_pool()
    test_ids = {json.loads(x)["drill_id"]
                for x in (svc_mod.ROOT / "data/processed/drills_test.jsonl").read_text().splitlines() if x}
    assert pool and not set(pool) & test_ids
    s = Assessments(Store(tmp_path / "real.sqlite3"))
    assert len(s.start("demo", 5)["drill_ids"]) == 5
    assert len(s.start("full", 20)["drill_ids"]) == 20


# ---- pages -------------------------------------------------------------------------------------------------

def answer(client, aid, pos, step=1, explanation="b should be 3", reply="What is 1 + 2?"):
    return client.post(f"/a/{aid}/d/{pos}", data={"step": step, "explanation": explanation, "reply": reply},
                       follow_redirects=True)


def test_tutor_flow_in_the_browser(client):
    r = client.post("/start", data={"name": "Olena K", "length": 5}, follow_redirects=True)
    assert r.status_code == 200 and r.url.path == "/a/1/d/0"
    assert "b = a + 2 = 4" in r.text and "Problem " in r.text
    r = answer(client, 1, 0)
    assert r.url.path == "/a/1/d/0/feedback"
    # D-18: the tutor reads only the generated text, no template sections, quotes or rating labels
    assert all(f"<p>{para}</p>" in r.text for para in FEEDBACK_TEXT.split("\n\n"))
    assert "teacher note" not in r.text and "Answer: 6" not in r.text and RATIONALE not in r.text
    # leave and come back: the start form resumes at the next drill
    r = client.post("/start", data={"name": "olena k", "length": 20}, follow_redirects=True)
    assert r.url.path == "/a/1/d/1"
    assert client.get("/a/1/d/0", follow_redirects=True).url.path == "/a/1/d/0/feedback"
    r = answer(client, 1, 1, explanation="")                  # missing explanation: form comes back, nothing saved
    assert r.status_code == 422 and "What is 1 + 2?" in r.text
    for pos in range(1, 5):
        answer(client, 1, pos, step=2 if pos > 2 else 1)
    r = client.get("/a/1", follow_redirects=True)
    assert r.url.path == "/a/1/profile" and RATIONALE not in r.text
    assert "Misses mistake" in r.text and "misses_mistake" not in r.text   # display names, not taxonomy ids


def test_expert_sees_tutors_profile_and_rationale(client):
    client.post("/start", data={"name": "Olena K", "length": 5})
    client.post("/start", data={"name": "Petro", "length": 5})
    for pos in range(5):
        answer(client, 1, pos, step=2 if pos < 3 else 1)
    client.post("/a/1/finish")
    r = client.get("/expert")
    assert "Olena K" in r.text and "Petro" in r.text and "Misses mistake" in r.text
    r = client.get("/expert/a/1")
    assert r.status_code == 200 and "misses_mistake" in r.text and "3 of 5" in r.text
    assert "Top weakness:</span> Misses mistake" in r.text and "Misses mistake: 3 of 5 drills" in r.text
    r = client.get("/expert/a/1/d/3")
    assert RATIONALE in r.text and "b should be 3" in r.text and "What is 1 + 2?" in r.text
    assert "Tutor&#39;s pick" in r.text and "Your pick" not in r.text


def test_reply_ratings_shown_and_feed_the_profile(client):
    client.post("/start", data={"name": "Olena K", "length": 5})
    r = answer(client, 1, 0, reply="The answer is 6.")       # stub: every dimension "No"
    assert "4 of 4 rated No" not in r.text and REPLY_RATIONALE not in r.text    # ratings reach the tutor as text only
    for pos in range(1, 5):
        answer(client, 1, pos, reply="The answer is 6." if pos < 3 else "What is 1 + 2?")
    r = client.get("/a/1", follow_redirects=True)
    assert "Not actionable" in r.text
    r = client.get("/expert/a/1/d/0")
    assert REPLY_RATIONALE in r.text and "reply_scorer/test" in r.text
    assert "4 of 4 rated No" in r.text and "Mistake Location:</b> No" in r.text      # the expert still sees ratings
    assert "Feedback the tutor read" in r.text and "Answer: 6" in r.text and "feedback_generator/v3" in r.text
    r = client.get("/expert/a/1/d/4")
    assert "No reply weakness" in r.text


def test_grader_failure_keeps_the_answer_unsaved(client, monkeypatch):
    client.post("/start", data={"name": "t", "length": 5})

    def boom(*a, **k):
        raise ConnectionError("network down")

    monkeypatch.setattr(eg, "run", boom)
    r = answer(client, 1, 0)
    assert r.status_code == 503 and "b should be 3" in r.text
    assert client.get("/a/1", follow_redirects=True).url.path == "/a/1/d/0"


def test_unknown_pages(client):
    assert client.get("/a/99").status_code == 404
    client.post("/start", data={"name": "t", "length": 5})
    assert client.get("/a/1/d/42").status_code == 404
