"""Phase 3 (slices S1, S2): raw StepVerify + MRBench -> drills, reply-quality items, grouped splits, frozen test.

    uv run python scripts/prepare_data.py

Applies only decisions recorded in docs/02_data_understanding/01_data_report.md and
docs/01_business_understanding/03_data_mining_goals.md:
- drills = StepVerify solutions with >= 2 teachers and a strict majority on the first wrong step (D-6, Q2);
  accepted step = that majority step; reference for explanations = the majority teachers' descriptions (Q3)
- the teacher's reply in StepVerify's dialog is kept as metadata only: it often points at the mistake, so it is
  never part of what the tutor sees
- reply-quality items = MRBench v3 dev MathDial dialogs with their human labels (Q6)
- splits by group_id = problem, so a problem and any MRBench conversation containing it share a split (Q7);
  drills stratified by error position; test files frozen by SHA-256
- explanation-grader reference items come from the teachers' own descriptions, never hand labels (D-8):
  held-out = one majority teacher's description graded against the others (gold: not "different");
  other-drill = a description from another drill in the same split, same majority error category (gold: "different")
- drills where every majority teacher wrote that there is no error are dropped (Q9); this happens after splits
  are assigned, so the other drills keep their split
- S2, reply references (Q10): MRBench v3 has no reference solution, so it is joined from MRBench V1/V2
  (`Ground_Truth_Solution`, by conversation_id) or, failing that, from the StepVerify drill whose student solution
  the dialogue contains; the drill link is kept for the D-10 check. Separate files, so earlier files are unchanged
- S2, DM-6 assessments: each split's reply items are shuffled once (fixed seed) and cut into disjoint 20-item
  assessments; every MRBench replier answers the same assessments
Re-running from raw gives identical files (fixed seed, sorted output).
"""

from __future__ import annotations

import hashlib
import json
import random
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
OUT = ROOT / "data" / "processed"
SEED = 20261129
SPLIT_SHARE = {"fewshot": 0.08, "dev": 0.46, "test": 0.46}
ASSESSMENT_SIZE = 20                          # drills per assessment (D-3)
LOG: list[str] = []
NO_ERROR = re.compile(r"no error|not an error|no mistake|nothing wrong|correct solution|correct answer|calculated correctly", re.IGNORECASE)

sys.path.insert(0, str(Path(__file__).parent))
from audit_mrbench import source_of


def log(msg: str) -> None:
    LOG.append(msg)
    print(msg)


def norm(text: str) -> str:
    return re.sub(r"\s+", " ", text.lower()).strip()


def short_hash(text: str, prefix: str) -> str:
    return prefix + hashlib.sha256(norm(text).encode("utf-8")).hexdigest()[:12]


def final_answer(text: str) -> str:
    return text.strip().splitlines()[-1].strip()


def position(step: int, n_steps: int) -> str:
    return "first" if step == 0 else ("late" if step >= n_steps - 2 else "middle")


def build_drills() -> list[dict]:
    rows = json.loads((RAW / "stepverify" / "stepverify.json").read_text(encoding="utf-8"))
    log(f"StepVerify annotations: {len(rows)}")
    by_solution: dict[str, list[dict]] = defaultdict(list)
    for r in rows:
        by_solution[norm(" ".join(r["student_incorrect_solution"]))].append(r)
    log(f"unique solutions: {len(by_solution)}")
    multi = [g for g in by_solution.values() if len(g) >= 2]
    log(f"solutions with >= 2 teachers: {len(multi)}")
    drills = []
    for g in multi:
        step, k = Counter(r["incorrect_index"] for r in g).most_common(1)[0]
        if k <= len(g) / 2:
            continue
        r0 = g[0]
        majority = [r for r in g if r["incorrect_index"] == step]
        student_turns = [t["text"] for t in r0["dialog_history"] if t["user"] != "Teacher"]
        teacher_turns = [t["text"] for t in r0["dialog_history"] if t["user"] == "Teacher"]
        drills.append({
            "drill_id": short_hash(r0["problem"], "d_"),
            "group_id": short_hash(r0["problem"], "g_"),
            "problem": r0["problem"].strip(),
            "steps": [s.strip() for s in r0["student_incorrect_solution"]],
            "student_explanation": student_turns[0].strip() if student_turns else "",
            "accepted_step": step,
            "error_position": position(step, len(r0["student_incorrect_solution"])),
            "teacher_descriptions": sorted({(r["error_description"] or "").strip() for r in majority} - {""}),
            "teacher_steps": sorted(r["incorrect_index"] for r in g),
            "n_teachers": len(g),
            # metadata only, never shown to the tutor or graded (D-2):
            "teacher_categories": sorted(r["error_category"] for r in majority),
            "teacher_reply": teacher_turns[-1].strip() if len(teacher_turns) > 1 else "",
            "reference_solution": r0["reference_solution"].strip(),
            "reference_answer": final_answer(r0["reference_solution"]),
        })
    log(f"drills (strict majority step): {len(drills)}; with a description: "
        f"{sum(bool(d['teacher_descriptions']) for d in drills)}")
    return sorted(drills, key=lambda d: d["drill_id"])


def says_no_error(drill: dict) -> bool:
    """Q9: every majority teacher's description says the student made no error."""
    d = drill["teacher_descriptions"]
    return bool(d) and all(NO_ERROR.search(t) for t in d)


def build_reply_items(drills: list[dict]) -> list[dict]:
    data = json.loads((RAW / "mrbench" / "mrbench_v3_devset.json").read_text(encoding="utf-8"))
    md = [r for r in data if source_of(r).startswith("MathDial")]
    log(f"MRBench v3 dev dialogs: {len(data)}; MathDial: {len(md)}")
    keys = {norm(d["problem"])[:120]: d["group_id"] for d in drills}
    items, matched = [], 0
    for r in md:
        hist = norm(r["conversation_history"])
        gid = next((g for k, g in keys.items() if k in hist), None)
        matched += gid is not None
        items.append({
            "item_id": "m_" + r["conversation_id"],
            "group_id": gid or short_hash(r["conversation_history"], "g_"),
            "history": r["conversation_history"].strip(),
            "responses": [{"tutor": t, "response": x["response"], "labels": x["annotation"]}
                          for t, x in sorted(r["tutor_responses"].items()) if x.get("annotation")],
        })
    log(f"MRBench items sharing a problem with a drill: {matched}")
    return sorted(items, key=lambda i: i["item_id"])


def assign_splits(drills: list[dict], items: list[dict]) -> dict[str, str]:
    """group_id -> split. Drill groups stratified by error position; remaining groups by share."""
    rng = random.Random(SEED)
    split_of: dict[str, str] = {}

    def deal(groups: list[str]) -> None:
        groups = sorted(set(groups) - set(split_of))
        rng.shuffle(groups)
        n = len(groups)
        cut1 = round(n * SPLIT_SHARE["fewshot"])
        cut2 = cut1 + round(n * SPLIT_SHARE["dev"])
        for i, g in enumerate(groups):
            split_of[g] = "fewshot" if i < cut1 else ("dev" if i < cut2 else "test")

    for pos in ("first", "middle", "late"):
        deal([d["group_id"] for d in drills if d["error_position"] == pos])
    deal([i["group_id"] for i in items])
    return split_of


def top_category(drill: dict) -> str:
    return Counter(drill["teacher_categories"]).most_common(1)[0][0]


def build_explanation_refs(drills: list[dict], split: str) -> list[dict]:
    """Reference items for the explanation grader from one split's drills (D-8, no hand labels)."""
    rng = random.Random(f"{SEED}:{split}")
    described = [d for d in drills if d["teacher_descriptions"]]
    refs = []

    def item(d: dict, kind: str, explanation: str, references: list[str], gold_different: bool, k: int) -> dict:
        return {"item_id": f"x_{d['drill_id'][2:]}_{kind}{k}", "drill_id": d["drill_id"], "group_id": d["group_id"],
                "kind": kind, "problem": d["problem"], "steps": d["steps"], "accepted_step": d["accepted_step"],
                "explanation": explanation, "references": references, "gold_different": gold_different,
                "split": split}

    for d in described:
        desc = d["teacher_descriptions"]
        if len(desc) >= 2:
            refs += [item(d, "heldout", x, [y for y in desc if y != x], False, k) for k, x in enumerate(desc)]
        same_cat = [o for o in described if o["group_id"] != d["group_id"] and top_category(o) == top_category(d)]
        pool = same_cat or [o for o in described if o["group_id"] != d["group_id"]]
        other = pool[rng.randrange(len(pool))]
        refs.append(item(d, "otherdrill", other["teacher_descriptions"][rng.randrange(len(other["teacher_descriptions"]))],
                         desc, True, 0))
    return refs


def build_reply_refs(items: list[dict], drills: list[dict]) -> list[dict]:
    """Q10: a reference solution per reply item (V1/V2 first, then the linked drill) and the drill link (D-10)."""
    gts = {}
    for name in ("MRBench_V1.json", "MRBench_V2.json"):
        for r in json.loads((RAW / "mrbench" / name).read_text(encoding="utf-8")):
            if source_of(r).startswith("MathDial") and (r.get("Ground_Truth_Solution") or "").strip():
                gts[r["conversation_id"]] = r["Ground_Truth_Solution"].strip()
    by_group = defaultdict(list)
    for d in drills:
        by_group[d["group_id"]].append(d)
    refs = []
    for it in items:
        hist = norm(it["history"])
        drill = next((d for d in by_group[it["group_id"]] if all(norm(s) in hist for s in d["steps"][:-1])), None)
        gt = gts.get(it["item_id"][2:])
        source = "mrbench_v1v2" if gt else ("stepverify" if drill else None)
        refs.append({"item_id": it["item_id"], "group_id": it["group_id"], "split": it["split"],
                     "drill_id": drill["drill_id"] if drill else None,
                     "reference_solution": gt or (drill["reference_solution"] if drill else None),
                     "reference_source": source})
    return refs


def build_assessments(items: list[dict], split: str) -> list[dict]:
    """DM-6: disjoint ASSESSMENT_SIZE-item assessments per replier; the remainder is left out."""
    ids = sorted(i["item_id"] for i in items)
    random.Random(f"{SEED}:{split}:assessments").shuffle(ids)
    chunks = [ids[k:k + ASSESSMENT_SIZE] for k in range(0, len(ids) - ASSESSMENT_SIZE + 1, ASSESSMENT_SIZE)]
    tutors = sorted({r["tutor"] for i in items for r in i["responses"]})
    return [{"assessment_id": f"a_{split}_{t}_{k}", "split": split, "tutor": t, "item_ids": c}
            for t in tutors for k, c in enumerate(chunks)]


def write_jsonl(path: Path, rows: list[dict]) -> str:
    text = "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in rows)
    path.write_text(text, encoding="utf-8")
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    drills = build_drills()
    items = build_reply_items(drills)
    split_of = assign_splits(drills, items)
    dropped = [d["drill_id"] for d in drills if says_no_error(d)]
    drills = [d for d in drills if not says_no_error(d)]
    log(f"dropped (majority teachers say no error, Q9): {len(dropped)} {dropped}; drills kept: {len(drills)}")
    hashes = {}
    for split in SPLIT_SHARE:
        d = [x | {"split": split} for x in drills if split_of[x["group_id"]] == split]
        m = [x | {"split": split} for x in items if split_of[x["group_id"]] == split]
        hashes[f"drills_{split}.jsonl"] = write_jsonl(OUT / f"drills_{split}.jsonl", d)
        hashes[f"replies_{split}.jsonl"] = write_jsonl(OUT / f"replies_{split}.jsonl", m)
        x = build_explanation_refs(d, split)
        hashes[f"explanation_refs_{split}.jsonl"] = write_jsonl(OUT / f"explanation_refs_{split}.jsonl", x)
        r = build_reply_refs(m, d)
        hashes[f"reply_refs_{split}.jsonl"] = write_jsonl(OUT / f"reply_refs_{split}.jsonl", r)
        a = build_assessments(m, split)
        hashes[f"profile_assessments_{split}.jsonl"] = write_jsonl(OUT / f"profile_assessments_{split}.jsonl", a)
        log(f"{split}: reply refs {dict(Counter(x['reference_source'] for x in r))}, "
            f"{sum(x['drill_id'] is not None for x in r)} linked to a drill; "
            f"{len(a)} assessments of {ASSESSMENT_SIZE} ({len(a) // max(1, len({x['tutor'] for x in a}))} per replier)")
        log(f"{split}: {len(d)} drills {dict(Counter(x['error_position'] for x in d))}, "
            f"{len(m)} reply items ({sum(len(x['responses']) for x in m)} labelled replies), "
            f"explanation refs {dict(Counter(i['kind'] for i in x))}")
    (OUT / "test.sha256").write_text("".join(f"{hashes[f]}  {f}\n" for f in ("drills_test.jsonl", "replies_test.jsonl",
                                                                          "explanation_refs_test.jsonl",
                                                                          "reply_refs_test.jsonl",
                                                                          "profile_assessments_test.jsonl")))
    (OUT / "SPLITS.md").write_text(
        "# Splits\n\nGenerated by `scripts/prepare_data.py` (seed "
        f"{SEED}). Split unit: `group_id` (problem). Shares: {SPLIT_SHARE}. Drill groups are stratified by "
        "error position; test files are frozen in `test.sha256`.\n\n```\n" + "\n".join(LOG) + "\n```\n",
        encoding="utf-8")


if __name__ == "__main__":
    main()
