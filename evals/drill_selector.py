"""Eval for drill_selector (DM-1). Deterministic: no LLM, no gold set; metrics over many seeded assessments.

Metrics (component-eval references/metrics.md, drill selector):
- coverage: share of assessments where every error position has >= 3 drills and every drill is
  explanation-gradable (has a teacher description), so no drill is lost for the explanation weakness
  (target 100%, DM-1; D-22 replaced ">= 3 gradable drills" with "all gradable")
- position share vs pool share (max absolute difference), described share
- exposure: how evenly drills are used across assessments (unused drills, max/min use)
- repeat assessments: how many disjoint 20-drill assessments one tutor can take from the pool
Baseline: 20 drills drawn uniformly at random from the pool.
"""

from __future__ import annotations

import random
from collections import Counter

from evals.common import PROCESSED, SEED, read_jsonl, save_result
from tutor_coach.components import drill_selector as ds
from tutor_coach.taxonomy import ErrorPosition

N_ASSESSMENTS = 500
K = 3   # minimum drills per error position


def summarise(assessments: list[list[dict]], pool: list[dict]) -> dict:
    positions = [p.value for p in ErrorPosition]
    pool_share = {p: sum(d["error_position"] == p for d in pool) / len(pool) for p in positions}
    covered, dev, described = 0, [], []
    use = Counter()
    for a in assessments:
        pos = Counter(d["error_position"] for d in a)
        gradable = sum(bool(d["teacher_descriptions"]) for d in a)
        covered += all(pos[p] >= K for p in positions) and gradable == len(a)
        dev.append(max(abs(pos[p] / len(a) - pool_share[p]) for p in positions))
        described.append(gradable / len(a))
        use.update(d["drill_id"] for d in a)
    counts = [use[d["drill_id"]] for d in pool]
    return {"assessments": len(assessments), "coverage_rate": round(covered / len(assessments), 3),
            "mean_described_share": round(sum(described) / len(described), 3),
            "mean_max_position_deviation": round(sum(dev) / len(dev), 3),
            "unused_drills": sum(c == 0 for c in counts), "use_min": min(counts), "use_max": max(counts)}


def run(split: str = "dev", **_) -> dict:
    pool = read_jsonl(PROCESSED / f"drills_{split}.jsonl")
    by_id = {d["drill_id"]: d for d in pool}
    seeds = [f"tutor{i:04d}" for i in range(N_ASSESSMENTS)]
    system = [[by_id[i] for i in ds.run(ds.Input(pool=pool, seed=s)).drill_ids] for s in seeds]
    rng = random.Random(SEED)
    baseline = [rng.sample(pool, 20) for _ in seeds]
    repeats, seen = 0, []
    while True:
        out = ds.run(ds.Input(pool=pool, seed="tutor0000", exclude=seen))
        if out.shortfall:
            break
        repeats += 1
        seen += out.drill_ids
    deterministic = all(ds.run(ds.Input(pool=pool, seed=s)).drill_ids == [d["drill_id"] for d in a]
                        for s, a in zip(seeds[:20], system[:20], strict=True))
    result = {"component": "drill_selector", "split": split, "n_pool": len(pool),
              "pool_positions": dict(Counter(d["error_position"] for d in pool)),
              "pool_described": sum(bool(d["teacher_descriptions"]) for d in pool),
              "system": summarise(system, pool), "baseline_random": summarise(baseline, pool),
              "full_disjoint_assessments_per_tutor": repeats, "deterministic": deterministic,
              "coverage_rule": f"every position >= {K} drills and every drill gradable (D-22)",
              "model": None, "prompt_version": None}
    result["path"] = str(save_result("drill_selector", split, "det", result))
    return result
