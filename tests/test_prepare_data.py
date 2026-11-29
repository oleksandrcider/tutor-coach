"""Invariants of data/processed (run scripts/prepare_data.py first). Guards against leakage and label drift."""

from __future__ import annotations

import hashlib
import json
from collections import defaultdict
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
PROCESSED = ROOT / "data" / "processed"
SPLITS = ["fewshot", "dev", "test"]
TAXONOMY = yaml.safe_load((ROOT / "data" / "taxonomy.yaml").read_text(encoding="utf-8"))
GRADED = set(TAXONOMY["error_type"]["graded"])
ALL_ERRORS = GRADED | set(TAXONOMY["error_type"]["not_graded"])


def read(name: str) -> list[dict]:
    return [json.loads(line) for line in (PROCESSED / name).read_text(encoding="utf-8").splitlines()]


@pytest.fixture(scope="module")
def bridge() -> dict[str, list[dict]]:
    return {s: read(f"bridge_{s}.jsonl") for s in SPLITS}


@pytest.fixture(scope="module")
def mrbench() -> dict[str, list[dict]]:
    return {s: read(f"mrbench_{s}.jsonl") for s in SPLITS}


def test_test_files_match_frozen_hash():
    for line in (PROCESSED / "test.sha256").read_text().splitlines():
        digest, name = line.split()
        assert hashlib.sha256((PROCESSED / name).read_bytes()).hexdigest() == digest, f"{name} changed"


@pytest.mark.parametrize("key", ["group_id", "conv_id", "session_id"])
def test_bridge_keys_never_span_splits(bridge, key):
    seen = defaultdict(set)
    for split, rows in bridge.items():
        for r in rows:
            seen[r[key]].add(split)
    assert not [k for k, v in seen.items() if len(v) > 1]


def test_groups_and_conversations_never_span_splits_across_datasets(bridge, mrbench):
    seen = defaultdict(set)
    for split in SPLITS:
        for r in bridge[split] + mrbench[split]:
            seen[("group", r["group_id"])].add(split)
            seen[("conv", r["conv_id"])].add(split)
        for r in mrbench[split]:
            for cid in r["matched_bridge_conv_ids"]:
                seen[("conv", cid)].add(split)
    assert not [k for k, v in seen.items() if len(v) > 1]


def test_bridge_labels_follow_taxonomy(bridge):
    for rows in bridge.values():
        for r in rows:
            assert r["annotations"], "conversation without annotations should have been dropped (T-3)"
            for a in r["annotations"]:
                assert a["error_type"] in ALL_ERRORS
                assert a["error_type_graded"] == (a["error_type"] in GRADED)
            graded = {a["error_type"] for a in r["annotations"] if a["error_type_graded"]}
            assert set(r["acceptable_error_types"]) == graded
            assert r["diagnosis_gradable"] == bool(graded)
            assert (r["primary_error_type"] in graded) if graded else r["primary_error_type"] is None


def test_alternatives_cover_every_item_and_match_annotations(bridge):
    items = {r["conv_id"]: r for rows in bridge.values() for r in rows}
    alts = read("alternatives.jsonl")
    assert {a["conv_id"] for a in alts} == set(items)
    for a in alts:
        assert [x["label"] for x in a["acceptable_error_types"]] == items[a["conv_id"]]["acceptable_error_types"]
        assert a["split"] == items[a["conv_id"]]["split"]


def test_mrbench_uses_only_labelled_versions(mrbench):
    for rows in mrbench.values():
        for r in rows:
            assert set(r["versions"]) <= {"V1", "V2", "v3_dev"}
            assert all(resp["labels"] for resp in r["responses"].values())


def test_human_sample_is_dev_only_and_unfilled(bridge):
    dev_ids = {r["conv_id"] for r in bridge["dev"] if r["diagnosis_gradable"]}
    rows = [json.loads(x) for x in (ROOT / "evals" / "human" / "s1_tutor_answers.jsonl").read_text().splitlines()]
    assert 25 <= len(rows) <= 45
    assert all(r["conv_id"] in dev_ids for r in rows)
    screen = ROOT / "data" / "processed" / "diagnosability_dev.jsonl"
    if screen.exists():   # rebuilt from the diagnosability screen (data report Q15)
        ok = {r["conv_id"] for r in map(json.loads, screen.read_text().splitlines()) if r["agreed"] == "diagnosable"}
        assert {r["conv_id"] for r in rows} == ok
    assert all([a["id"] for a in r["answers"]] == ["mistake", "why", "next_step", "reply"] for r in rows)
