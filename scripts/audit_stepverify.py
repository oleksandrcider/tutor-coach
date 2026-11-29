"""Audit StepVerify (phase-1/2 back-loop, BRIDGE replacement candidate): uv run python scripts/audit_stepverify.py

Prints and saves docs/02_data_understanding/stats/stepverify.json. Observes only; no cleaning.
"""

from __future__ import annotations

import json
from collections import Counter

from audit_common import RAW, describe, distribution, normalize, print_dist, save_stats, word_count


def main() -> None:
    rows = json.loads((RAW / "stepverify" / "stepverify.json").read_text(encoding="utf-8"))
    fields = list(rows[0].keys())
    stats: dict = {"rows": len(rows), "fields": fields,
                   "nulls": {f: sum(r.get(f) in (None, "", []) for r in rows) for f in fields}}

    probs = Counter(normalize(r["problem"]) for r in rows)
    stats["unique_problems"] = len(probs)
    stats["solutions_per_problem"] = dict(Counter(probs.values()))
    sols = Counter(normalize(" ".join(r["student_incorrect_solution"])) for r in rows)
    stats["exact_duplicate_solutions"] = sum(c - 1 for c in sols.values() if c > 1)
    stats["topic"] = distribution([r["topic"] for r in rows])

    # error location
    n_steps = [len(r["student_incorrect_solution"]) for r in rows]
    stats["steps_per_solution"] = describe(n_steps)
    idx = [r["incorrect_index"] for r in rows]
    stats["incorrect_index"] = distribution([str(i) for i in idx])
    stats["incorrect_index_relative"] = describe([i / max(1, n - 1) for i, n in zip(idx, n_steps, strict=True)
                                                  if isinstance(i, int)])
    stats["incorrect_step_matches_index"] = sum(
        isinstance(r["incorrect_index"], int) and 0 <= r["incorrect_index"] < len(r["student_incorrect_solution"])
        and normalize(r["student_incorrect_solution"][r["incorrect_index"]]) == normalize(r["incorrect_step"])
        for r in rows)

    # error cause
    stats["error_category"] = distribution([r["error_category"] for r in rows])
    stats["error_description_words"] = describe([word_count(r["error_description"] or "") for r in rows])
    stats["error_description_unique"] = len({normalize(r["error_description"] or "") for r in rows})

    # dialog
    stats["dialog_turns"] = describe([len(r["dialog_history"]) for r in rows])
    stats["dialog_last_speaker"] = distribution([r["dialog_history"][-1]["user"] for r in rows if r["dialog_history"]])
    stats["problem_words"] = describe([word_count(r["problem"]) for r in rows])

    # overlap with MathDial (raw) and MRBench (processed MathDial items)
    md = {}
    for s in ("train", "test"):
        for x in (RAW / "mathdial" / f"{s}.jsonl").read_text().splitlines():
            r = json.loads(x)
            md.setdefault(normalize(r["question"]), set()).add(s)
    in_md = [normalize(r["problem"]) in md for r in rows]
    stats["mathdial_overlap"] = {
        "stepverify_rows_with_problem_in_mathdial": sum(in_md),
        "unique_problems_in_mathdial": sum(p in md for p in probs),
        "mathdial_split_of_matched": dict(Counter(s for p in probs if p in md for s in md[p])),
    }
    mb = []
    for s in ("fewshot", "dev", "test"):
        mb += [json.loads(x) | {"_split": s}
               for x in (RAW.parent / "processed" / f"mrbench_{s}.jsonl").read_text().splitlines()]
    mb_text = {normalize(m["mathdial_problem"]): m["_split"] for m in mb if m.get("mathdial_problem")}
    hist_text = [normalize(" ".join(t.get("text", "") for t in m["history"])) for m in mb]
    stats["mrbench_overlap"] = {
        "by_mathdial_problem_field": sum(p in mb_text for p in probs),
        "problem_text_inside_mrbench_history": sum(any(p[:120] in h for h in hist_text) for p in probs),
    }

    path = save_stats("stepverify", stats)
    print(json.dumps({k: v for k, v in stats.items() if k not in ("error_category", "incorrect_index", "topic",
                                                                  "dialog_last_speaker")}, indent=1, default=str))
    for k in ("error_category", "incorrect_index", "topic", "dialog_last_speaker"):
        print_dist(k, stats[k])
    print("saved", path)


if __name__ == "__main__":
    main()
