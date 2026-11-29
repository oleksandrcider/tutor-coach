"""Phase-3 data preparation: data/raw -> data/processed (re-runnable, deterministic).

Applies only decisions recorded in docs/02_data_understanding/01_data_report.md (Q1-Q12, T-1..T-5):
  - T-3 / Q1: drop annotations whose error type is free text; drop conversations left with none
  - Q2: free-text strategy / intention -> "other"
  - T-1, T-4: diagnose / imprecise kept but not gradable for diagnosis
  - Q4: one item per conversation; every expert annotation kept; graded labels from any expert are acceptable
  - Q5, Q7: split by connected group (BRIDGE session + matching MRBench dialogs + MathDial problem)
  - Q8: MRBench v3 test (unlabelled) not used; Q9: MRBench duplicates merged

Run: uv run python scripts/prepare_data.py
"""

from __future__ import annotations

import hashlib
import json
import random
import re
from collections import Counter, defaultdict
from pathlib import Path

import yaml
from audit_common import RAW, ROOT, load_json, normalize
from audit_overlap import bridge_turns, mrb_turns, tail_key

SEED = 20261129
SPLIT_SHARES = {"fewshot": 0.10, "dev": 0.45, "test": 0.45}
PROCESSED = ROOT / "data" / "processed"
CANONICAL = re.compile(r"^[a-z]+([_-][a-z]+)*$")
MATHDIAL_ID = re.compile(r"^\d+-[0-9a-f]{8}-")  # e.g. "221-362eb11a-..."; Bridge ids are numeric (optionally "_n")
QUESTION = re.compile(r"The question is:\s*(.+?)(?:\n|$)", re.IGNORECASE)
TURN_SPLIT = re.compile(r"(?:^|\n)\s*(?=(?:Tutor|Student)\s*:)", re.IGNORECASE)
SPEAKER = re.compile(r"^\s*(Tutor|Student)\s*:\s*", re.IGNORECASE)
MRB_LABELLED = {"V1": "MRBench_V1.json", "V2": "MRBench_V2.json", "v3_dev": "mrbench_v3_devset.json"}

TAXONOMY = yaml.safe_load((ROOT / "data" / "taxonomy.yaml").read_text(encoding="utf-8"))
GRADED_ERRORS = TAXONOMY["error_type"]["graded"]
ALL_ERRORS = GRADED_ERRORS + TAXONOMY["error_type"]["not_graded"]
STRATEGIES = set(TAXONOMY["strategy"]["labels"])
INTENTIONS = set(TAXONOMY["intention"]["labels"])
DIMENSIONS = TAXONOMY["reply_quality"]["dimensions"]
DRILL_FORM = yaml.safe_load((ROOT / "src" / "tutor_coach" / "drill_form.yaml").read_text(encoding="utf-8"))

log_lines: list[str] = []


def log(msg: str) -> None:
    print(msg)
    log_lines.append(msg)


def clean_text(text: str) -> str:
    """Replace non-breaking spaces, collapse runs of spaces/tabs, strip. Keeps the wording unchanged."""
    text = text.replace("\xa0", " ")
    text = re.sub(r"[ \t]+", " ", text)
    return re.sub(r"\s*\n\s*", "\n", text).strip()


def short_hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:12]


def is_canonical(label: str) -> bool:
    return bool(CANONICAL.match(label.strip()))


class UnionFind:
    def __init__(self) -> None:
        self.parent: dict[str, str] = {}

    def find(self, x: str) -> str:
        self.parent.setdefault(x, x)
        while self.parent[x] != x:
            self.parent[x] = self.parent[self.parent[x]]
            x = self.parent[x]
        return x

    def union(self, a: str, b: str) -> None:
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.parent[max(ra, rb)] = min(ra, rb)


# ---------------------------------------------------------------------------------------------
# BRIDGE
# ---------------------------------------------------------------------------------------------
def build_bridge() -> list[dict]:
    rows = []
    for split in ["train", "validation", "test"]:
        rows += load_json(RAW / "bridge" / f"{split}.json")
    log(f"BRIDGE raw rows: {len(rows)}")

    by_cid: dict[str, list[dict]] = defaultdict(list)
    for r in rows:
        by_cid[r["c_id"]].append(r)
    log(f"BRIDGE unique conversations (c_id): {len(by_cid)}")

    items, dropped_annotations, dropped_convs = [], 0, 0
    for c_id in sorted(by_cid):
        group = by_cid[c_id]
        annotations = []
        for r in group:
            if not is_canonical(r["e"]):  # T-3 / Q1
                dropped_annotations += 1
                continue
            strategy = r["z_what"] if r["z_what"] in STRATEGIES else "other"   # Q2
            intention = r["z_why"] if r["z_why"] in INTENTIONS else "other"
            annotations.append({
                "error_type": r["e"],
                "error_type_graded": r["e"] in GRADED_ERRORS,
                "strategy": strategy,
                "strategy_raw": None if strategy != "other" else clean_text(r["z_what"]),
                "intention": intention,
                "intention_raw": None if intention != "other" else clean_text(r["z_why"]),
                "expert_reply": clean_text(" ".join(t["text"] for t in r["c_r_"])),
                "expert_continuation": [{"speaker": t["user"], "text": clean_text(t["text"])} for t in r["c_revision"]],
            })
        if not annotations:
            dropped_convs += 1
            continue
        first = group[0]
        history = [{"speaker": t["user"], "text": clean_text(t["text"])} for t in first["c_h"]]
        graded = [a["error_type"] for a in annotations if a["error_type_graded"]]
        counts = Counter(graded)
        primary = max(counts, key=lambda k: (counts[k], -graded.index(k))) if graded else None
        items.append({
            "conv_id": "c_" + short_hash(normalize(" ".join(f"{t['speaker']} {t['text']}" for t in history))),
            "bridge_c_id": c_id,
            "session_id": c_id.split("_")[0],
            "lesson_topic": clean_text(first["lesson_topic"]),
            "history": history,
            "novice_reply": clean_text(" ".join(t["text"] for t in first["c_r"])),
            "annotations": annotations,
            "n_expert_annotations": len(annotations),
            "acceptable_error_types": sorted(set(graded)),
            "primary_error_type": primary,
            "diagnosis_gradable": bool(graded),
            "mrbench_ids": [],
            "_tail": tail_key(bridge_turns(first["c_h"])),
        })
    log(f"Dropped free-text error annotations (T-3): {dropped_annotations}")
    log(f"Dropped conversations with no canonical error label (T-3): {dropped_convs}")
    log(f"BRIDGE items kept: {len(items)}; diagnosis-gradable: {sum(i['diagnosis_gradable'] for i in items)}")
    assert len({i["conv_id"] for i in items}) == len(items), "conv_id collision in BRIDGE"
    return items


# ---------------------------------------------------------------------------------------------
# MRBench
# ---------------------------------------------------------------------------------------------
def parse_mrb_history(history: str) -> list[dict]:
    turns = []
    for part in TURN_SPLIT.split(history):
        if not part.strip():
            continue
        m = SPEAKER.match(part)
        speaker = m.group(1).lower() if m else "unknown"
        turns.append({"speaker": speaker, "text": clean_text(SPEAKER.sub("", part))})
    return turns


def build_mrbench(bridge: list[dict]) -> list[dict]:
    by_mid: dict[str, dict] = {}
    versions: dict[str, list[str]] = defaultdict(list)
    raw_count = 0
    # v3_dev first, then V2/V1 overlay (their 8-dimension labels agree with v3_dev on shared dims)
    for v in ["v3_dev", "V2", "V1"]:
        for r in load_json(RAW / "mrbench" / MRB_LABELLED[v]):
            raw_count += 1
            mid = r["conversation_id"]
            versions[mid].append(v)
            rec = by_mid.setdefault(mid, {"mrbench_id": mid, "history_raw": r["conversation_history"],
                                          "topic": None, "data_source": None, "responses": {}})
            rec["topic"] = rec["topic"] or r.get("Topic")
            rec["data_source"] = rec["data_source"] or r.get("Data")
            for tutor, x in (r.get("anno_llm_responses") or r.get("tutor_responses") or {}).items():
                resp = rec["responses"].setdefault(tutor, {"response": clean_text(x["response"]), "labels": {}})
                for dim, label in (x.get("annotation") or {}).items():
                    resp["labels"].setdefault("Humanlikeness" if dim == "humanlikeness" else dim, label)
    log(f"MRBench labelled records read (V1+V2+v3 dev): {raw_count}; unique conversation ids: {len(by_mid)}")

    bridge_by_id = {i["bridge_c_id"].replace("_", ""): i for i in bridge}
    bridge_by_tail: dict[str, list[dict]] = defaultdict(list)
    for i in bridge:
        bridge_by_tail[i["_tail"]].append(i)

    items = []
    for mid in sorted(by_mid):
        rec = by_mid[mid]
        id_hit = bridge_by_id.get(mid)
        tail_hits = bridge_by_tail.get(tail_key(mrb_turns(rec["history_raw"])), [])
        matches = [id_hit] if id_hit else tail_hits
        source = rec["data_source"] or ("MathDial" if MATHDIAL_ID.match(mid) else "Bridge")
        question = QUESTION.search(rec["history_raw"])
        conv_id = matches[0]["conv_id"] if len(matches) == 1 else "m_" + short_hash(normalize(rec["history_raw"]))
        items.append({
            "conv_id": conv_id,
            "mrbench_id": mid,
            "data_source": source,
            "versions": sorted(set(versions[mid])),
            "topic": rec["topic"],
            "history": parse_mrb_history(rec["history_raw"]),
            "matched_bridge_conv_ids": sorted(m["conv_id"] for m in matches),
            "mathdial_problem": short_hash(normalize(question.group(1))) if question and source == "MathDial" else None,
            "responses": {t: rec["responses"][t] for t in sorted(rec["responses"])},
            "_hist_norm": normalize(rec["history_raw"]),
        })
        for m in matches:
            m["mrbench_ids"].append(mid)
    log(f"MRBench items: {len(items)} (Bridge {sum(i['data_source'] == 'Bridge' for i in items)}, "
        f"MathDial {sum(i['data_source'] == 'MathDial' for i in items)}); "
        f"matched to BRIDGE: {sum(bool(i['matched_bridge_conv_ids']) for i in items)}; "
        f"sharing a BRIDGE conv_id: {sum(i['conv_id'].startswith('c_') for i in items)}")
    return items


# ---------------------------------------------------------------------------------------------
# Groups and splits
# ---------------------------------------------------------------------------------------------
def assign_groups(bridge: list[dict], mrbench: list[dict]) -> None:
    uf = UnionFind()
    for i in bridge:
        uf.union(f"conv:{i['conv_id']}", f"session:{i['session_id']}")
    hist_owner: dict[str, str] = {}
    for m in mrbench:
        node = f"mrb:{m['mrbench_id']}"
        uf.find(node)
        for cid in m["matched_bridge_conv_ids"]:
            uf.union(node, f"conv:{cid}")
        if m["mathdial_problem"]:
            uf.union(node, f"problem:{m['mathdial_problem']}")
        if m["_hist_norm"] in hist_owner:              # Q9: identical histories stay together
            uf.union(node, hist_owner[m["_hist_norm"]])
        hist_owner.setdefault(m["_hist_norm"], node)
    for i in bridge:
        i["group_id"] = "g_" + short_hash(uf.find(f"conv:{i['conv_id']}"))
    for m in mrbench:
        m["group_id"] = "g_" + short_hash(uf.find(f"mrb:{m['mrbench_id']}"))


def assign_splits(bridge: list[dict], mrbench: list[dict]) -> None:
    """Greedy stratified assignment of whole groups to splits (seeded)."""
    strata = GRADED_ERRORS + ["not_gradable", "mrbench"]
    groups: dict[str, Counter] = defaultdict(Counter)
    for i in bridge:
        groups[i["group_id"]][i["primary_error_type"] or "not_gradable"] += 1
    for m in mrbench:
        groups[m["group_id"]]["mrbench"] += 1
    totals = Counter()
    for c in groups.values():
        totals.update(c)
    target = {s: {k: share * totals[k] for k in strata} for s, share in SPLIT_SHARES.items()}

    rng = random.Random(SEED)
    order = sorted(groups)
    rng.shuffle(order)
    order.sort(key=lambda g: -sum(groups[g].values()))  # big groups first (stable after shuffle)
    current = {s: Counter() for s in SPLIT_SHARES}
    assignment = {}
    def cost(split: str, add: Counter) -> float:
        total = 0.0
        for s in SPLIT_SHARES:
            for k in strata:
                have = current[s][k] + (add[k] if s == split else 0)
                total += ((have - target[s][k]) / (totals[k] or 1)) ** 2
        return total

    for g in order:
        best = min(SPLIT_SHARES, key=lambda s: (cost(s, groups[g]), list(SPLIT_SHARES).index(s)))
        assignment[g] = best
        current[best].update(groups[g])
    for i in bridge:
        i["split"] = assignment[i["group_id"]]
    for m in mrbench:
        m["split"] = assignment[m["group_id"]]


# ---------------------------------------------------------------------------------------------
# Output
# ---------------------------------------------------------------------------------------------
def write_jsonl(path: Path, rows: list[dict]) -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = "".join(json.dumps({k: v for k, v in r.items() if not k.startswith("_")},
                              ensure_ascii=False, sort_keys=True) + "\n" for r in rows)
    path.write_text(text, encoding="utf-8")
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


DIAGNOSABILITY_DEV = ROOT / "data" / "processed" / "diagnosability_dev.jsonl"


def write_human_sample(bridge: list[dict]) -> Path:
    """Dev items for the user to answer as a tutor (parser check, judge calibration).

    If the diagnosability screen has run (scripts/screen_diagnosable.py, data report Q15), the sample is every dev
    drill both screen models rated diagnosable — drills a tutor can't diagnose from the shown context would give
    meaningless answers. Otherwise: 8 per graded error type.
    """
    rng = random.Random(SEED)
    dev = [i for i in bridge if i["split"] == "dev" and i["diagnosis_gradable"]]
    if DIAGNOSABILITY_DEV.exists():
        ok = {r["conv_id"] for r in map(json.loads, DIAGNOSABILITY_DEV.read_text(encoding="utf-8").splitlines())
              if r["agreed"] == "diagnosable"}
        picked = sorted((i for i in dev if i["conv_id"] in ok), key=lambda i: i["conv_id"])
    else:
        per_type = {e: sorted((i for i in dev if i["primary_error_type"] == e), key=lambda i: i["conv_id"])
                    for e in GRADED_ERRORS}
        picked = []
        for e in GRADED_ERRORS:
            pool = per_type[e]
            picked += rng.sample(pool, min(8, len(pool)))
        picked = sorted(picked, key=lambda i: i["conv_id"])[:32]
    rows = [{"conv_id": i["conv_id"], "lesson_topic": i["lesson_topic"], "history": i["history"],
             "form_version": DRILL_FORM["version"],
             "answers": [{"id": q["id"], "question": q["text"], "answer": ""} for q in DRILL_FORM["questions"]],
             "intended_error_type": "", "context_sufficient": None} for i in picked]
    path = ROOT / "evals" / "human" / "s1_tutor_answers.jsonl"

    def has_answers(row: dict) -> bool:
        answers = row.get("answers") if isinstance(row.get("answers"), list) else []
        return bool(row.get("intended_error_type") or any(a.get("answer") for a in answers))

    if path.exists() and any(has_answers(json.loads(x)) for x in path.read_text(encoding="utf-8").splitlines()):
        log("human sample already has answers — left unchanged")
        return path
    write_jsonl(path, rows)
    return path


def main() -> None:
    bridge = build_bridge()
    mrbench = build_mrbench(bridge)
    assign_groups(bridge, mrbench)
    assign_splits(bridge, mrbench)

    hashes = {}
    for split in SPLIT_SHARES:
        b = [i for i in bridge if i["split"] == split]
        m = [i for i in mrbench if i["split"] == split]
        hashes[f"bridge_{split}.jsonl"] = write_jsonl(PROCESSED / f"bridge_{split}.jsonl", b)
        hashes[f"mrbench_{split}.jsonl"] = write_jsonl(PROCESSED / f"mrbench_{split}.jsonl", m)
        dist = Counter(i["primary_error_type"] or "not_gradable" for i in b)
        log(f"split {split:<8} BRIDGE {len(b):>4}  MRBench {len(m):>4}  "
            f"groups {len({i['group_id'] for i in b} | {i['group_id'] for i in m}):>4}  "
            + "  ".join(f"{k}={dist.get(k, 0)}" for k in GRADED_ERRORS + ['not_gradable']))

    alternatives = [{
        "conv_id": i["conv_id"],
        "split": i["split"],
        "acceptable_error_types": [
            {"label": lab, "source": "expert_annotation",
             "experts": sum(a["error_type"] == lab for a in i["annotations"])}
            for lab in i["acceptable_error_types"]],
        "contested": len(i["acceptable_error_types"]) > 1,
        "acceptable_strategies": None,  # S2: equivalence groups + MRBench-rated replies
    } for i in bridge]
    hashes["alternatives.jsonl"] = write_jsonl(PROCESSED / "alternatives.jsonl", alternatives)
    log(f"alternatives: {len(alternatives)} rows; diagnosis-gradable with >1 acceptable error type: "
        f"{sum(a['contested'] for a in alternatives)}")

    (PROCESSED / "test.sha256").write_text(
        "".join(f"{hashes[f]}  {f}\n" for f in ["bridge_test.jsonl", "mrbench_test.jsonl"]), encoding="utf-8")
    human = write_human_sample(bridge)
    log(f"human sample: {sum(1 for _ in human.open())} items -> {human.relative_to(ROOT)}")

    (PROCESSED / "SPLITS.md").write_text(
        "# Splits (generated by scripts/prepare_data.py — do not edit)\n\n"
        f"- Seed: `{SEED}`\n- Shares: {SPLIT_SHARES}\n"
        "- Unit: connected group = BRIDGE session + MRBench dialogs matching it + MathDial dialogs on the same problem\n"
        "- Stratified by primary graded error type (+ not gradable, + MRBench dialog count)\n\n"
        "## Log\n\n```\n" + "\n".join(log_lines) + "\n```\n\n## SHA-256\n\n```\n"
        + "".join(f"{h}  {f}\n" for f, h in sorted(hashes.items())) + "```\n", encoding="utf-8")
    print(f"\nWrote {PROCESSED.relative_to(ROOT)}/ (SPLITS.md, test.sha256, alternatives.jsonl, splits)")


if __name__ == "__main__":
    main()
