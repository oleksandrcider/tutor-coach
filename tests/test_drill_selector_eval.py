"""DM-1 coverage rule (D-22): every position has >= 3 drills and every drill is explanation-gradable."""

from __future__ import annotations

from evals import drill_selector as ev


def drill(i: int, pos: str, described: bool = True) -> dict:
    return {"drill_id": f"d_{i:03d}", "error_position": pos, "teacher_descriptions": ["x"] if described else []}


def assessment(undescribed: int = 0, late: int = 4) -> list[dict]:
    positions = ["first"] * 5 + ["middle"] * (15 - late) + ["late"] * late
    return [drill(i, p, described=i >= undescribed) for i, p in enumerate(positions)]


def test_counts_when_all_gradable_and_every_position_has_three():
    a = assessment()
    assert ev.summarise([a], a)["coverage_rate"] == 1.0


def test_one_ungradable_drill_fails():
    a = assessment(undescribed=1)
    assert ev.summarise([a], a)["coverage_rate"] == 0.0


def test_thin_position_fails():
    a = assessment(late=2)
    assert ev.summarise([a], a)["coverage_rate"] == 0.0
