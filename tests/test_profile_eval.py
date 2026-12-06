"""DM-6 eval metrics: top-1 agreement and false-weakness rate over (gold, predicted) profile pairs."""

from __future__ import annotations

from evals import profile_aggregator as ev
from tutor_coach.taxonomy import NO_WEAKNESS, REPLY_DIMENSIONS

FINE = dict.fromkeys(REPLY_DIMENSIONS, "Yes")


def labels(weak_dim: str | None) -> dict:
    return FINE | ({weak_dim: "No"} if weak_dim else {})


def prof(weak: list[str | None]) -> ev.pa.Output:
    return ev.profile("a", [(f"r{i}", labels(w)) for i, w in enumerate(weak)], margin=0.0)


def test_profile_from_labels():
    assert prof(["Actionability"] * 4 + [None] * 16).top_weakness == "not_actionable"
    assert prof([None] * 20).top_weakness == NO_WEAKNESS


def test_compare_counts_top1_and_false_weaknesses():
    act, loc = ["Actionability"] * 4 + [None] * 16, ["Mistake_Location"] * 4 + [None] * 16
    pairs = [(prof(act), prof(act)),            # agree
             (prof(act), prof(loc)),            # wrong top, 1 false weakness
             (prof([None] * 20), prof([None] * 20))]   # agree on "none"
    m = ev.compare(pairs)
    assert m["n"] == 3 and m["top1"] == round(2 / 3, 3)
    assert (m["predicted_weaknesses"], m["false_weaknesses"], m["false_weakness"]) == (2, 1, 0.5)
