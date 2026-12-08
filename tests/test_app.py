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
    for pos in range(5):                                      # right step, wrong explanation in all 5 (100%)
        answer(client, 1, pos, explanation="the units are wrong")
    client.post("/a/1/finish")
    r = client.get("/expert")
    assert "Olena K" in r.text and "Petro" in r.text and "Misexplains mistake" in r.text
    r = client.get("/expert/a/1")
    assert r.status_code == 200 and "misexplains_mistake" in r.text and "5 of 5" in r.text
    assert "Top weakness:</span> Misexplains mistake" in r.text and "Misexplains mistake: 5 of 5 drills" in r.text
    assert "Needs work" in r.text and "at or above 40% and in at least 3 drills" in r.text and "Not enough evidence yet" in r.text
    r = client.get("/expert/a/1/d/3")
    assert RATIONALE in r.text and "the units are wrong" in r.text and "What is 1 + 2?" in r.text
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


def test_presentation_page_reads_the_repo(client):
    """The Presentation page needs no API key and shows what the registry, config and eval summary say."""
    import yaml

    from tutor_coach.app import presentation
    from tutor_coach.llm import ROOT

    r = client.get("/presentation")
    assert r.status_code == 200
    registry = yaml.safe_load((ROOT / "src/tutor_coach/registry.yaml").read_text())
    config = yaml.safe_load((ROOT / "src/tutor_coach/config.yaml").read_text())
    for c in registry:
        assert c["name"] in r.text
        if c.get("model_call"):
            assert config["prompts"][c["name"]] in r.text      # the version the code runs, not a typed-in one
    ctx = presentation.context()
    assert set(ctx["evaluation"]["groups"]) == {c["name"] for c in registry}
    assert all(ctx["evaluation"]["groups"][c["name"]] for c in registry), "every component has an eval row"
    assert ctx["walk"]["result"]["feedback"]["text"][:40] in r.text
    assert len(ctx["agent"]["skills"]) == len(list((ROOT / ".claude/skills").glob("*/SKILL.md")))


def test_presentation_score_and_verdict_cells():
    from tutor_coach.app.presentation import _score, _verdict

    assert _score("98.9% (CI 97.9–99.7), 376 of 380")["lead"] == "98.9%"
    assert _score("**0.875** (0.831–0.912) / 0.878 (0.844–0.908); precision 0.83")["lead"] == "0.875 / 0.878"
    assert _verdict("**not met**: 4 feedbacks differ")["kind"] == "not"
    assert _verdict("met (point estimate)")["kind"] == "met"
    assert _verdict("—")["kind"] == "none"
    assert _verdict("raw: gold-limited")["label"] == "Raw"


def test_presentation_scoreboard_and_demo(client):
    from tutor_coach.app import presentation
    names = [c["name"] for c in presentation.components()]
    board = presentation.evaluation(names)["board"]
    assert set(board) == set(names)                      # one headline result per component
    parts = board["reply_scorer"]["row"]["score"]["parts"]
    assert [name for name, _ in parts] == ["Identification", "Location", "Guidance", "Actionability"]
    demo = presentation.demo()
    assert len(demo["cases"]) == 5 and all(c["explanation"] and c["reply"] for c in demo["cases"])
    html = client.get("/presentation").text
    assert 'class="tbl board"' in html and demo["tutor"] in html and "9 weeks" in html


def test_presentation_is_a_deck_with_final_test_metrics(client):
    """The page is a slide deck; its metrics slides name results as statistics and show the final test figures only."""
    import re

    from tutor_coach.app import presentation
    html = client.get("/presentation").text
    sections = re.findall(r'<section class="slide" data-sec="([^"]+)"', html)
    assert list(dict.fromkeys(sections)) == ["Business", "Data", "Scope", "System", "Components", "Prototype", "Results", "AI assistant"]
    assert sections.count("Components") == 12              # per component: its data in and out, then its metric
    assert sections.count("Results") == 1                  # all results on one slide
    ctx = presentation.context()
    by = {m["name"]: m for m in ctx["metrics"]}
    assert [r["stat"] for r in by["explanation_grader"]["rows"]] == ["False positive rate", "Recall"]
    prof = by["profile_aggregator"]
    assert [r["stat"] for r in prof["rows"]] == ["Precision of “needs work”", "Recall of “needs work”"]
    f = prof["facts"]
    assert prof["rows"][0]["score"] == f'{f["both"] / f["system"]:.3f}' and prof["rows"][1]["score"] == f'{f["both"] / f["human"]:.3f}'
    assert abs(1 - f["both"] / f["system"] - float(f["false"]) / float(f["flagged"])) < 1e-9     # precision is the summary's rate, turned around
    assert f["accuracy"]["score"] in html and by["drill_selector"]["facts"]["random_rate"] in html
    assert all(m["rows"] for m in ctx["metrics"]), "every component has a final test result"
    f = by["explanation_grader"]["facts"]
    fpr = f["same_bad"] / (f["same_ok"] + f["same_bad"])   # the picture's counts give the reported score
    assert f"{fpr:.1%}" == by["explanation_grader"]["rows"][0]["score"]
    metrics_html = "".join(re.findall(r'aria-label="(?:Metrics for|All results).*?</section>\s*(?=<section class="slide"|{|\Z)', html, flags=re.DOTALL))
    assert metrics_html.count("Verdict") == 6             # five slides with a result table, plus the overview
    for banned in (r"[Ff]alse penalty", r"Detection", r"\bCI\b", r"\braw\b", r"superseded", r"reviewed references"):
        assert not re.search(banned, metrics_html), banned
    assert html.count("<section") == html.count("</section>") and "&gt;" not in re.sub(r"<pre.*?</pre>", "", html, flags=re.DOTALL)
    assert "few-shot" not in html                           # that split feeds no shipped prompt, so the deck leaves it out
    assert set(ctx["io"]) == {c["name"] for c in ctx["components"]}     # each component shows its recorded data
    assert html.count('<pre class="js">') == 2 * len(ctx["components"]) and "&#34;tutor_step&#34;</b>: 2" in html
    assert ctx["data"]["drill"]["problem"][:40] in html and ctx["data"]["mrbench"]["replies"][0]["text"] in html


def test_presentation_shows_how_the_profile_test_set_is_built():
    """The profile slide's worked assessment is recomputed from the label files and must give the recorded flags."""
    import json

    from tutor_coach.app import presentation
    build = presentation._profile_build_example().get("build")
    if not build:
        return                                              # result or label files absent in this checkout
    res = presentation._latest_result("profile_aggregator", "*_test_*.json")
    rec = next(a for a in res["assessments"] if a["assessment_id"].endswith(f'_{build["tutor"]}_{build["at"]}'))
    assert [r["a"]["flag"].replace(" ", "_") for r in build["rows"]] == rec["gold_flags"]
    assert [r["b"]["flag"].replace(" ", "_") for r in build["rows"]] == rec["predicted_flags"]
    assert len(build["tutors"]) * build["per"] == res["n_assessments"] and all(len(r["a"]["cells"]) == build["size"] for r in build["rows"])
    reply = presentation._reply_build_example()
    assert len(reply["dialogue"]) == reply["repliers"] and json.dumps(reply["dialogue"]).count('"x"') % 2 == 0   # left out on both sides


def test_password_guards_every_page_when_set(tmp_path, grader, monkeypatch):
    monkeypatch.setenv("TUTOR_COACH_PASSWORD", "s3cret")
    c = TestClient(create_app(Store(tmp_path / "app.sqlite3"), POOL))
    for path in ("/", "/expert", "/static/app.css"):
        assert c.get(path).status_code == 401
    assert c.get("/", auth=("anyone", "wrong")).status_code == 401
    assert c.get("/", headers={"Authorization": "Basic not-base64!"}).status_code == 401
    assert c.get("/expert", auth=("anyone", "s3cret")).status_code == 200


def test_expert_lists_the_test_set_profiles(client):
    """The Expert tab also shows the DM-6 test profiles (MRBench repliers), built with the current rule."""
    from tutor_coach.app import eval_profiles
    profiles = eval_profiles.load()
    if not profiles:
        pytest.skip("test-set files or the reply scorer's test result are not in this checkout")
    r = client.get("/expert")
    assert "Test-set profiles" in r.text and r.text.count("/expert/test/") == len(profiles) == 32
    pid, p = next((k, v) for k, v in profiles.items() if v["system"]["top_weakness"] != "none")
    r = client.get(f"/expert/test/{pid}")
    assert r.status_code == 200 and p["tutor"] in r.text and "Against the profile from human labels" in r.text
    assert "Needs work" in r.text and "not a tutor who used the app" in r.text
    assert client.get("/expert/test/nope").status_code == 404
