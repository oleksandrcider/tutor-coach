"""Simulated tutors: design coverage and no leakage into the test split."""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
RUN = ROOT / "data" / "simulated" / "answers" / "s1_dev_v3.jsonl"
PERSONAS = yaml.safe_load((ROOT / "data" / "simulated" / "personas.yaml").read_text(encoding="utf-8"))
TAXONOMY = yaml.safe_load((ROOT / "data" / "taxonomy.yaml").read_text(encoding="utf-8"))


def test_every_diagnosis_weakness_has_three_personas_plus_competent():
    gold = Counter(p["gold_top_weakness"] for p in PERSONAS["personas"])
    for w in TAXONOMY["weaknesses"]["diagnosis"]:
        assert gold[w] >= 3, w
    assert gold["none"] >= 3


def test_simulated_drills_come_from_dev_only():
    ids = {s: {json.loads(x)["conv_id"] for x in (ROOT / "data" / "processed" / f"bridge_{s}.jsonl").read_text().splitlines()}
           for s in ["fewshot", "dev", "test"]}
    used = {json.loads(x)["conv_id"] for x in RUN.read_text().splitlines()}
    assert used <= ids["dev"]
    assert not used & (ids["test"] | ids["fewshot"])


def test_injection_flags_are_consistent():
    for x in RUN.read_text().splitlines():
        r = json.loads(x)
        assert r["injected"] == (r["believed_type"] not in r["acceptable_error_types"])
        assert set(r["answers"]) == {"mistake", "why", "next_step", "reply"}
