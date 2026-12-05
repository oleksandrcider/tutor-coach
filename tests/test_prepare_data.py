"""Checks on scripts/prepare_data.py outputs (run the script first; tests read data/processed/)."""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

import pytest

from evals.common import verify_test_hash

ROOT = Path(__file__).resolve().parents[1]
P = ROOT / "data" / "processed"
SPLITS = ("fewshot", "dev", "test")


def load(name: str) -> list[dict]:
    return [json.loads(x) for x in (P / name).read_text(encoding="utf-8").splitlines()]


@pytest.fixture(scope="module")
def data():
    if not (P / "drills_dev.jsonl").exists():
        pytest.skip("run scripts/prepare_data.py first")
    return {s: {"drills": load(f"drills_{s}.jsonl"), "replies": load(f"replies_{s}.jsonl")} for s in SPLITS}


def test_groups_never_cross_splits(data):
    owner = {}
    for s in SPLITS:
        for x in data[s]["drills"] + data[s]["replies"]:
            assert owner.setdefault(x["group_id"], s) == s


def test_drill_pool_matches_decision_d6(data):
    drills = [d for s in SPLITS for d in data[s]["drills"]]
    # 162 majority-step solutions minus 2 where every majority teacher says there is no error (Q9)
    assert len(drills) == 160 and len({d["drill_id"] for d in drills}) == 160
    for d in drills:
        c = Counter(d["teacher_steps"])
        assert d["n_teachers"] >= 2 and c[d["accepted_step"]] > d["n_teachers"] / 2
        assert 0 <= d["accepted_step"] < len(d["steps"])


def test_no_drill_where_teachers_say_there_is_no_error(data):
    import scripts.prepare_data as prep
    assert not any(prep.says_no_error(d) for s in SPLITS for d in data[s]["drills"])
    assert prep.says_no_error({"teacher_descriptions": ["there is no error, this is a correct solution"]})
    assert not prep.says_no_error({"teacher_descriptions": ["no error here", "added 10 twice"]})


def test_teacher_reply_is_not_in_what_the_tutor_sees(data):
    for d in (d for s in SPLITS for d in data[s]["drills"]):
        if d["teacher_reply"]:
            assert d["teacher_reply"] not in d["student_explanation"] and d["teacher_reply"] not in d["steps"]


def test_reply_items_keep_human_labels(data):
    items = [i for s in SPLITS for i in data[s]["replies"]]
    assert len(items) == 224
    assert all(r["labels"] for i in items for r in i["responses"])


def test_explanation_refs_come_from_the_same_split_and_annotations(data):
    for s in SPLITS:
        drills = {d["drill_id"]: d for d in data[s]["drills"]}
        refs = load(f"explanation_refs_{s}.jsonl")
        assert refs and all(r["split"] == s and r["drill_id"] in drills for r in refs)
        descs = {d["drill_id"]: d["teacher_descriptions"] for d in drills.values()}
        others = {x for v in descs.values() for x in v}
        for r in refs:
            own = descs[r["drill_id"]]
            if r["kind"] == "heldout":
                assert not r["gold_different"] and r["explanation"] in own and r["explanation"] not in r["references"]
                assert set(r["references"]) | {r["explanation"]} == set(own)
            else:
                assert r["kind"] == "otherdrill" and r["gold_different"] and r["references"] == own
                assert r["explanation"] in others and r["explanation"] not in own


def test_test_split_is_frozen(data):
    verify_test_hash()   # raises SystemExit if a test file changed

