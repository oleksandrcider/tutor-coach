"""Drill selector (DM-1): picks a stratified set of drills for one assessment. Deterministic, seeded."""

from __future__ import annotations

import random
from collections import Counter

from pydantic import BaseModel, Field

from tutor_coach.taxonomy import GRADED_ERRORS, ErrorType
from tutor_coach.tracing import span


class DrillItem(BaseModel):
    conv_id: str
    primary_error_type: ErrorType


class Input(BaseModel):
    assessment_id: str
    pool: list[DrillItem] = Field(min_length=1)
    n_drills: int = 20          # D-3
    seed: int


class Output(BaseModel):
    assessment_id: str
    conv_ids: list[str]
    per_type: dict[str, int]
    shortfall: dict[str, int]   # types with fewer pool items than their quota
    rationale: str


def run(inp: Input) -> Output:
    with span("drill_selector", inp.assessment_id, seed=inp.seed) as rec:
        rng = random.Random(inp.seed)
        quota = inp.n_drills // len(GRADED_ERRORS)
        by_type = {e: sorted(d.conv_id for d in inp.pool if d.primary_error_type == e) for e in GRADED_ERRORS}
        chosen, shortfall = [], {}
        for e in GRADED_ERRORS:
            take = min(quota, len(by_type[e]))
            chosen += rng.sample(by_type[e], take)
            if take < quota:
                shortfall[e] = quota - take
        # fill the remainder (n not divisible by #types, or shortfalls) from unused items
        rest = sorted({d.conv_id for d in inp.pool} - set(chosen))
        chosen += rng.sample(rest, min(inp.n_drills - len(chosen), len(rest)))
        rng.shuffle(chosen)
        type_of = {d.conv_id: d.primary_error_type for d in inp.pool}
        per_type = dict(Counter(type_of[c] for c in chosen))
        rec["n"] = len(chosen)
        return Output(assessment_id=inp.assessment_id, conv_ids=chosen, per_type=per_type, shortfall=shortfall,
                      rationale=f"{quota} drills per graded error type, seed {inp.seed}"
                                + (f"; short of items for {shortfall}" if shortfall else ""))
