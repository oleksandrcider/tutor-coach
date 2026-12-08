"""DM-6 eval metrics (D-21): flag agreement, false needs_work rate and top-1 over (gold, predicted) profile pairs."""

from __future__ import annotations

from evals import profile_aggregator as ev
from tutor_coach.taxonomy import NO_WEAKNESS, REPLY_DIMENSIONS

FINE = dict.fromkeys(REPLY_DIMENSIONS, "Yes")


def labels(weak_dim: str | None) -> dict:
    return FINE | ({weak_dim: "No"} if weak_dim else {})


def prof(weak: list[str | None]) -> ev.pa.Output:
    return ev.profile("a", [(f"r{i}", labels(w)) for i, w in enumerate(weak)])


ACT, LOC = ["Actionability"] * 12 + [None] * 8, ["Mistake_Location"] * 12 + [None] * 8   # 60%: needs work


def test_profile_from_labels():
    assert prof(ACT).top_weakness == "not_actionable"
    assert prof([None] * 20).top_weakness == NO_WEAKNESS
    assert prof(["Actionability"] * 6 + [None] * 14).top_weakness == NO_WEAKNESS   # 30%: not enough evidence yet
    assert ev.flags(prof([None] * 20)) == ["fine"] * 4


def test_compare_counts_flags_top1_and_false_weaknesses():
    pairs = [(prof(ACT), prof(ACT)),            # agree
             (prof(ACT), prof(LOC)),            # wrong top, 1 false weakness, 2 opposite flags
             (prof([None] * 20), prof([None] * 20))]   # agree on "none"
    m = ev.compare(pairs)
    assert m["n"] == 3 and m["top1"] == round(2 / 3, 3)
    assert (m["predicted_weaknesses"], m["false_weaknesses"], m["false_weakness"]) == (2, 1, 0.5)
    assert m["opposite_flags"] == 2 and m["flag_agreement"] == round(10 / 12, 3)


def test_baseline_and_same_tutor_ceiling():
    gold = [prof(LOC), prof(LOC), prof(ACT)]
    b = ev.baseline(gold)
    assert b["top_weakness"] == "no_mistake_location" and b["top1"] == round(2 / 3, 3)
    assert b["false_weakness"] == round(1 / 3, 3)              # reported for all 3, wrong on the last
    c = ev.ceiling(["t1", "t1", "t1"], gold)                   # pairs: (loc, loc) ok, (loc, act) x2 not
    assert c["pairs"] == 3 and c["top1"] == round(1 / 3, 3)
    assert b["flag"] == "fine" and b["flag_agreement"] == round(9 / 12, 3)   # 9 fine, 3 needs work
    assert c["flag_agreement"] == round(8 / 12, 3)          # (loc, loc) 4 of 4, (loc, act) 2 of 4 twice
