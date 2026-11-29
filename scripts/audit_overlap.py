"""Phase-2: measure overlap between MRBench and BRIDGE conversations (leakage risk). Read-only.

Matching rules (reported separately):
  - id rule:   BRIDGE c_id with "_" removed == MRBench conversation_id  (e.g. 2895106_109 -> 2895106109)
  - text rule: normalized last two turns of the history are identical (tutor question + student mistake)

Run: uv run python scripts/audit_overlap.py
"""

from __future__ import annotations

import re
from collections import Counter

from audit_common import RAW, load_json, normalize, save_stats

MRB_FILES = {"V1": "MRBench_V1.json", "V2": "MRBench_V2.json", "v3_dev": "mrbench_v3_devset.json",
             "v3_test": "mrbench_v3_testset.json"}
TURN_SPLIT = re.compile(r"(?:^|\n)\s*(?=(?:Tutor|Student)\s*:)", re.IGNORECASE)
SPEAKER = re.compile(r"^\s*(Tutor|Student)\s*:\s*", re.IGNORECASE)


def mrb_turns(history: str) -> list[str]:
    parts = [p for p in TURN_SPLIT.split(history) if p.strip()]
    return [normalize(SPEAKER.sub(lambda m: m.group(1) + " ", p)) for p in parts]


def bridge_turns(turns: list[dict]) -> list[str]:
    return [normalize(f"{t.get('user', '')} {t.get('text', '')}") for t in turns]


def tail_key(turns: list[str], n: int = 2) -> str:
    return " || ".join(turns[-n:])


def responses(record: dict) -> dict:
    return record.get("anno_llm_responses") or record.get("tutor_responses") or {}


def main() -> None:
    bridge = []
    for split in ["train", "validation", "test"]:
        for r in load_json(RAW / "bridge" / f"{split}.json"):
            bridge.append({**r, "_split": split})
    by_id: dict[str, list[dict]] = {}
    by_tail: dict[str, list[dict]] = {}
    for r in bridge:
        by_id.setdefault(r["c_id"].replace("_", ""), []).append(r)
        by_tail.setdefault(tail_key(bridge_turns(r["c_h"])), []).append(r)

    # union of MRBench dialogs across versions, keyed by conversation_id (labels are identical across versions)
    mrb: dict[str, dict] = {}
    in_versions: dict[str, set] = {}
    for v, f in MRB_FILES.items():
        for r in load_json(RAW / "mrbench" / f):
            mrb.setdefault(r["conversation_id"], r)
            in_versions.setdefault(r["conversation_id"], set()).add(v)

    rows = []
    for cid, r in mrb.items():
        id_hit = by_id.get(cid, [])
        tail_hit = by_tail.get(tail_key(mrb_turns(r["conversation_history"])), [])
        rows.append({"id": cid, "versions": sorted(in_versions[cid]), "id_hit": id_hit, "tail_hit": tail_hit})

    matched = [x for x in rows if x["id_hit"] or x["tail_hit"]]
    both = [x for x in matched if x["id_hit"] and x["tail_hit"]
            and {b["c_id"] for b in x["id_hit"]} & {b["c_id"] for b in x["tail_hit"]}]
    stats: dict = {
        "mrbench_unique_dialogs_all_versions": len(rows),
        "matched_to_bridge": len(matched),
        "matched_by_id_rule": sum(1 for x in rows if x["id_hit"]),
        "matched_by_text_rule": sum(1 for x in rows if x["tail_hit"]),
        "matched_by_both_same_item": len(both),
        "matched_by_version": {v: sum(1 for x in matched if v in x["versions"]) for v in MRB_FILES},
        "matched_bridge_c_ids": len({b["c_id"] for x in matched for b in x["id_hit"] + x["tail_hit"]}),
        "matched_bridge_rows": len({id(b) for x in matched for b in x["id_hit"] + x["tail_hit"]}),
        "matched_bridge_rows_by_split": dict(Counter(
            b["_split"] for b in {id(b): b for x in matched for b in x["id_hit"] + x["tail_hit"]}.values())),
    }

    # does MRBench's "Novice" equal BRIDGE c_r, and "Expert" equal one of the BRIDGE c_r_ annotations?
    novice_eq = expert_eq = novice_n = expert_n = 0
    for x in matched:
        r = mrb[x["id"]]
        items = {id(b): b for b in x["id_hit"] + x["tail_hit"]}.values()
        resp = responses(r)
        if "Novice" in resp:
            novice_n += 1
            nov = normalize(resp["Novice"]["response"])
            novice_eq += any(nov == normalize(" ".join(t["text"] for t in b["c_r"])) or
                             nov in normalize(" ".join(t["text"] for t in b["c_r"])) for b in items)
        if "Expert" in resp:
            expert_n += 1
            exp = normalize(resp["Expert"]["response"])
            expert_eq += any(exp == normalize(" ".join(t["text"] for t in b["c_r_"])) for b in items)
    stats["mrbench_novice_equals_bridge_c_r"] = {"dialogs_with_novice": novice_n, "equal_or_contained": novice_eq}
    stats["mrbench_expert_equals_bridge_c_r_"] = {"dialogs_with_expert": expert_n, "equal": expert_eq}

    unmatched_bridge_like = [x["id"] for x in rows if not (x["id_hit"] or x["tail_hit"]) and x["id"].isdigit()]
    stats["numeric_id_dialogs_not_matched"] = {"count": len(unmatched_bridge_like), "examples": unmatched_bridge_like[:10]}
    stats["labelled_bridge_dialogs_in_mrbench"] = sum(
        1 for x in matched if x["versions"] != ["v3_test"])

    path = save_stats("overlap", stats)
    for k, v in stats.items():
        print(f"{k}: {v}")
    print(f"\nStats -> {path}")


if __name__ == "__main__":
    main()
