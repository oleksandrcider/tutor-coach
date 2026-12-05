"""Audit StepVerify: uv run python scripts/audit_stepverify.py

Prints and saves docs/02_data_understanding/stats/stepverify.json. Observes only; no cleaning.
"""

from __future__ import annotations

import itertools
import json
from collections import Counter, defaultdict

from audit_common import RAW, describe, distribution, normalize, print_dist, save_stats, word_count
from sklearn.metrics import cohen_kappa_score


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

    # overlap with MRBench: StepVerify problem text inside MRBench conversation histories (raw files)
    hist = []
    for name in ("mrbench_v3_devset.json", "mrbench_v3_testset.json"):
        hist += [normalize(m["conversation_history"]) for m in json.loads((RAW / "mrbench" / name).read_text())]
    stats["mrbench_overlap"] = {"problems_inside_mrbench_v3_history": sum(any(p[:120] in h for h in hist)
                                                                          for p in probs)}

    # teacher agreement: solutions annotated by >= 2 teachers (pairs of annotations of the same solution)
    groups: dict[str, list[dict]] = defaultdict(list)
    for r in rows:
        groups[normalize(" ".join(r["student_incorrect_solution"]))].append(r)
    multi = [g for g in groups.values() if len(g) >= 2]
    pairs = [(a, b) for g in multi for a, b in itertools.combinations(g, 2)]
    same = lambda f, P: round(sum(a[f] == b[f] for a, b in P) / len(P), 3)
    kappa = lambda f, P: round(cohen_kappa_score([str(a[f]) for a, _ in P], [str(b[f]) for _, b in P]), 3)
    cats = sorted({r["error_category"] for r in rows})
    stats["teacher_agreement"] = {
        "solutions_with_2plus_teachers": len(multi), "pairs": len(pairs),
        "step_same": same("incorrect_index", pairs), "step_kappa": kappa("incorrect_index", pairs),
        "step_within_one": round(sum(abs(a["incorrect_index"] - b["incorrect_index"]) <= 1 for a, b in pairs)
                                 / len(pairs), 3),
        "category_same": same("error_category", pairs), "category_kappa": kappa("error_category", pairs),
        "category_specific_agreement": {
            c: round(2 * sum(a["error_category"] == c == b["error_category"] for a, b in pairs)
                     / max(1, sum((a["error_category"] == c) + (b["error_category"] == c) for a, b in pairs)), 2)
            for c in cats},
        "category_top_confusions": Counter(tuple(sorted((a["error_category"], b["error_category"])))
                                           for a, b in pairs if a["error_category"] != b["error_category"]
                                           ).most_common(5),
    }

    # drill pool under D-6: >= 2 teachers and a strict majority on the step
    pool = []
    for g in multi:
        step, k = Counter(r["incorrect_index"] for r in g).most_common(1)[0]
        if k > len(g) / 2:
            n = len(g[0]["student_incorrect_solution"])
            pool.append({"step": step, "n_teachers": len(g), "minority": len(g) - k,
                         "pos": "first" if step == 0 else ("late" if step >= n - 2 else "middle"),
                         "descs": sum(bool((r["error_description"] or "").strip()) for r in g
                                      if r["incorrect_index"] == step)})
    stats["drill_pool_majority_step"] = {
        "solutions": len(pool), "with_majority_description": sum(p["descs"] > 0 for p in pool),
        "error_position": dict(Counter(p["pos"] for p in pool)),
        "teachers_per_solution": dict(sorted(Counter(p["n_teachers"] for p in pool).items())),
        "annotations": sum(p["n_teachers"] for p in pool), "minority_annotations": sum(p["minority"] for p in pool),
    }

    path = save_stats("stepverify", stats)
    print(json.dumps({k: v for k, v in stats.items() if k not in ("error_category", "incorrect_index", "topic",
                                                                  "dialog_last_speaker")}, indent=1, default=str))
    for k in ("error_category", "incorrect_index", "topic", "dialog_last_speaker"):
        print_dist(k, stats[k])
    print("saved", path)


if __name__ == "__main__":
    main()
