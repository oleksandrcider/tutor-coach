"""Drill selector: contract, determinism, stratification, exclusion, small pools."""

from __future__ import annotations

import json

import pytest
from pydantic import ValidationError

from tutor_coach.components import drill_selector as ds


def drill(i: int, pos: str, described: bool = True) -> dict:
    return {"drill_id": f"d_{i:03d}", "error_position": pos, "teacher_descriptions": ["x"] if described else []}


POOL = ([drill(i, "first") for i in range(10)] + [drill(i, "middle") for i in range(10, 40)]
        + [drill(i, "late", described=i % 2 == 0) for i in range(40, 52)])


def test_contract_requires_seed():
    with pytest.raises(ValidationError):
        ds.Input(pool=POOL)


def test_same_seed_same_assessment_and_different_seeds_differ():
    a = ds.run(ds.Input(pool=POOL, seed="t1"))
    assert a == ds.run(ds.Input(pool=POOL, seed="t1"))
    assert a.drill_ids != ds.run(ds.Input(pool=POOL, seed="t2")).drill_ids


def test_size_uniqueness_and_positions():
    out = ds.run(ds.Input(pool=POOL, seed="t1"))
    assert len(out.drill_ids) == 20 == len(set(out.drill_ids)) and out.shortfall == 0
    assert all(v >= 3 for v in out.per_position.values())
    assert sum(out.per_position.values()) == 20


def test_described_drills_first():
    out = ds.run(ds.Input(pool=POOL, seed="t1"))
    assert out.described == 20   # 6 described late drills are enough for the late seats


def test_exclude_and_small_pool():
    first = ds.run(ds.Input(pool=POOL, seed="t1"))
    second = ds.run(ds.Input(pool=POOL, seed="t1", exclude=first.drill_ids))
    assert not set(first.drill_ids) & set(second.drill_ids)
    tiny = ds.run(ds.Input(pool=POOL[:5], seed="t1"))
    assert len(tiny.drill_ids) == 5 and tiny.shortfall == 15


def test_allocate_minimum_and_proportion():
    assert ds.allocate(20, {"first": 17, "middle": 40, "late": 16}, 3) == {"first": 5, "middle": 11, "late": 4}
    assert ds.allocate(20, {"first": 2, "middle": 40, "late": 16}, 3)["first"] == 2


def test_on_real_dev_pool():
    from pathlib import Path
    path = Path(__file__).resolve().parents[2] / "data" / "processed" / "drills_dev.jsonl"
    if not path.exists():
        pytest.skip("run scripts/prepare_data.py first")
    pool = [json.loads(x) for x in path.read_text().splitlines()]
    out = ds.run(ds.Input(pool=pool, seed="t1"))
    assert len(out.drill_ids) == 20 and out.described == 20 and min(out.per_position.values()) >= 3
