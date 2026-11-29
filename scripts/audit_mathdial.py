"""Audit MathDial (phase-2 back-loop for slice S1): uv run python scripts/audit_mathdial.py

Prints and saves docs/02_data_understanding/stats/mathdial.json. Observes only; no cleaning.
"""

from __future__ import annotations

import json
import re
from collections import Counter

from audit_common import RAW, describe, distribution, normalize, print_dist, save_stats, word_count

SPLITS = ("train", "test")
MOVE = re.compile(r"^\((\w+)\)")
NAME_PREFIX = re.compile(r"^\S+ is a 7th grade student\.\s*")


def final_number(text: str) -> str | None:
    nums = re.findall(r"-?\d[\d,]*\.?\d*", text.strip().splitlines()[-1] if text.strip() else "")
    return nums[-1].replace(",", "").rstrip(".") if nums else None


def turns(conv: str) -> list[tuple[str, str]]:
    out = []
    for t in conv.split("|EOM|"):
        speaker, _, text = t.partition(":")
        out.append((speaker.strip(), text.strip()))
    return out


def main() -> None:
    rows = {s: [json.loads(x) for x in (RAW / "mathdial" / f"{s}.jsonl").read_text().splitlines()] for s in SPLITS}
    allr = [r | {"split": s} for s, rs in rows.items() for r in rs]
    fields = list(allr[0].keys())
    stats: dict = {"rows": {s: len(rs) for s, rs in rows.items()}, "fields": fields}
    stats["nulls"] = {f: sum(r.get(f) in (None, "", []) for r in allr) for f in fields}
    qids = Counter(r["qid"] for r in allr)
    stats["unique_problems"] = len(qids)
    stats["conversations_per_problem"] = dict(Counter(qids.values()))
    q_split = {}
    for r in allr:
        q_split.setdefault(normalize(r["question"]), set()).add(r["split"])
    stats["problems_in_both_splits"] = sum(len(v) > 1 for v in q_split.values())
    stats["scenario"] = distribution([r["scenario"] for r in allr])

    # conversations
    conv = [turns(r["conversation"]) for r in allr]
    stats["turns_per_conversation"] = describe([len(c) for c in conv])
    stats["words_per_conversation"] = describe([sum(word_count(t) for _, t in c) for c in conv])
    stats["question_words"] = describe([word_count(r["question"]) for r in allr])
    stats["incorrect_solution_words"] = describe([word_count(r["student_incorrect_solution"]) for r in allr])
    moves = [m.group(1) for c in conv for sp, t in c if sp == "Teacher" and (m := MOVE.match(t))]
    stats["teacher_moves"] = distribution(moves)
    stats["teacher_turns_without_move_label"] = sum(1 for c in conv for sp, t in c if sp == "Teacher"
                                                    and not MOVE.match(t))

    # labels / annotations
    stats["student_profile"] = distribution([NAME_PREFIX.sub("", r["student_profile"]) for r in allr])
    stats["self_correctness"] = distribution([r["self-correctness"] for r in allr])
    stats["self_typical_confusion"] = distribution([r["self-typical-confusion"] for r in allr])
    tdc = [r["teacher_described_confusion"] or "" for r in allr]
    stats["teacher_described_confusion_words"] = describe([word_count(t) for t in tdc])
    stats["teacher_described_confusion_unique"] = len({normalize(t) for t in tdc})
    stats["teacher_described_confusion_top"] = Counter(normalize(t) for t in tdc).most_common(15)

    # is the "incorrect" solution actually incorrect? (final numbers)
    same = [r for r in allr if final_number(r["student_incorrect_solution"]) is not None
            and final_number(r["student_incorrect_solution"]) == final_number(r["ground_truth"])]
    stats["incorrect_solution_final_equals_ground_truth"] = len(same)

    # overlap with MRBench (processed MathDial items carry the problem text)
    mb = []
    for s in ("fewshot", "dev", "test"):
        p = RAW.parent / "processed" / f"mrbench_{s}.jsonl"
        mb += [json.loads(x) | {"_split": s} for x in p.read_text().splitlines()]
    mb_md = [m for m in mb if m.get("mathdial_problem")]
    md_by_q = {normalize(r["question"]): r["split"] for r in allr}
    hits = [m for m in mb_md if normalize(m["mathdial_problem"]) in md_by_q]
    stats["mrbench_overlap"] = {
        "mrbench_mathdial_items": len(mb_md),
        "matched_by_problem_text": len(hits),
        "matched_mathdial_split": dict(Counter(md_by_q[normalize(m["mathdial_problem"])] for m in hits)),
        "matched_mrbench_split": dict(Counter(m["_split"] for m in hits)),
    }

    path = save_stats("mathdial", stats)
    print(json.dumps({k: v for k, v in stats.items() if k not in ("student_profile", "teacher_moves", "scenario",
                                                                  "self_correctness", "self_typical_confusion")},
                     indent=1, default=str)[:4000])
    for k in ("scenario", "teacher_moves", "student_profile", "self_correctness", "self_typical_confusion"):
        print_dist(k, stats[k])
    print("saved", path)


if __name__ == "__main__":
    main()
