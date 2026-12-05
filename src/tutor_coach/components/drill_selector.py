"""Drill selector (DM-1): pick one assessment's drills from a pool. Deterministic, no LLM.

Rules (docs/01_business_understanding/03_data_mining_goals.md, DM-1 and D-3):
- size n (default 20, D-3), no drill twice, drills the tutor has already seen are excluded;
- drills with a teacher description come first, so every drill can grade the explanation (the
  misexplains_mistake weakness needs >= k = 3 gradable drills); undescribed drills only fill a shortfall;
- error positions (first / middle / late) follow the pool's shares, with at least `min_per_position` each when
  the pool allows, so a tutor who misses late mistakes can show it;
- the order is shuffled so positions don't come in blocks. Same seed -> same assessment.
"""

from __future__ import annotations

import random

from pydantic import BaseModel, Field

from tutor_coach.taxonomy import ErrorPosition
from tutor_coach.tracing import span

SEED = 20261129


class Input(BaseModel):
    pool: list[dict] = Field(description="drills (data/processed/drills_<split>.jsonl rows)")
    n: int = 20
    seed: str = Field(description="e.g. the tutor id; same seed -> same assessment")
    exclude: list[str] = Field(default_factory=list, description="drill_ids already seen by this tutor")
    min_per_position: int = 3


class Output(BaseModel):
    drill_ids: list[str]
    per_position: dict[str, int]
    described: int = Field(description="drills with a teacher description (explanation gradable)")
    shortfall: int = Field(description="n minus drills returned, when the pool is too small")


def allocate(n: int, available: dict[str, int], minimum: int) -> dict[str, int]:
    """Seats per position: proportional to the pool, at least `minimum` (capped by availability)."""
    total = sum(available.values())
    seats = {p: min(minimum, available[p]) for p in available}
    left = min(n, total) - sum(seats.values())
    while left > 0:
        # largest remaining deficit against the proportional target, ties broken by position order
        want = {p: n * available[p] / total - seats[p] for p in available if seats[p] < available[p]}
        p = max(want, key=lambda k: (want[k], -list(available).index(k)))
        seats[p] += 1
        left -= 1
    return seats


def run(inp: Input) -> Output:
    with span("drill_selector", inp.seed, n=inp.n, pool=len(inp.pool), excluded=len(inp.exclude)) as rec:
        rng = random.Random(f"{SEED}:{inp.seed}")
        seen = set(inp.exclude)
        pool = sorted((d for d in inp.pool if d["drill_id"] not in seen), key=lambda d: d["drill_id"])
        positions = [p.value for p in ErrorPosition]
        by_pos = {p: [d for d in pool if d["error_position"] == p] for p in positions}
        seats = allocate(inp.n, {p: len(v) for p, v in by_pos.items()}, inp.min_per_position)
        chosen = []
        for p in positions:
            group = by_pos[p][:]
            rng.shuffle(group)
            group.sort(key=lambda d: not d["teacher_descriptions"])   # stable: described first, shuffled within
            chosen += group[: seats[p]]
        rng.shuffle(chosen)
        out = Output(drill_ids=[d["drill_id"] for d in chosen],
                     per_position={p: sum(d["error_position"] == p for d in chosen) for p in positions},
                     described=sum(bool(d["teacher_descriptions"]) for d in chosen),
                     shortfall=inp.n - len(chosen))
        rec.update(selected=len(chosen), described=out.described, shortfall=out.shortfall)
        return out
