"""Eval: drill selector (DM-1). Metrics: coverage (every graded type >= 3 per assessment), balance, shortfall.

Why these: a drill set that misses a type cannot reveal a weakness on it; k = 3 (D-4) needs >= 3 drills.
"""

from __future__ import annotations

from collections import Counter

from evals.common import PROCESSED, read_jsonl, save_result
from tutor_coach.components import drill_selector
from tutor_coach.taxonomy import GRADED_ERRORS

N_ASSESSMENTS = 500


def run(split: str = "dev", **_) -> dict:
    pool = [drill_selector.DrillItem(conv_id=r["conv_id"], primary_error_type=r["primary_error_type"])
            for r in read_jsonl(PROCESSED / f"bridge_{split}.jsonl") if r["diagnosis_gradable"]]
    outs = [drill_selector.run(drill_selector.Input(assessment_id=f"a{i}", pool=pool, seed=i))
            for i in range(N_ASSESSMENTS)]
    min_counts = [min(o.per_type.get(t, 0) for t in GRADED_ERRORS) for o in outs]
    # baseline: uniform random 20 drills from the pool (no stratification)
    import random
    rng = random.Random(0)
    type_of = {d.conv_id: d.primary_error_type for d in pool}
    base_min = []
    for _ in range(N_ASSESSMENTS):
        c = Counter(type_of[x] for x in rng.sample(sorted(type_of), 20))
        base_min.append(min(c.get(t, 0) for t in GRADED_ERRORS))
    result = {
        "component": "drill_selector", "split": split, "pool_size": len(pool),
        "pool_per_type": dict(Counter(d.primary_error_type for d in pool)),
        "assessments": N_ASSESSMENTS,
        "metrics": {
            "coverage_all_types_ge_3": round(sum(m >= 3 for m in min_counts) / N_ASSESSMENTS, 3),
            "min_drills_per_type": min(min_counts),
            "assessments_with_shortfall": sum(bool(o.shortfall) for o in outs),
            "unique_drill_sets": len({tuple(sorted(o.conv_ids)) for o in outs}),
        },
        "baseline_uniform_random": {"coverage_all_types_ge_3": round(sum(m >= 3 for m in base_min) / N_ASSESSMENTS, 3)},
        "target": "every graded type >= 3 times in 100% of assessments (DM-1)",
    }
    result["path"] = str(save_result("drill_selector", split, "v1", result))
    return result
