"""Test-set profiles for the Expert pages: MRBench's 8 repliers as tutors, one profile per 20-reply test assessment.

Read-only and no LLM call: the replies and human labels come from data/processed, the scorer's labels from the reply
scorer's recorded test run, and each profile is profile_aggregator run on them with the current config, the same
way evals/profile_aggregator.py builds it (a dimension whose human label the blind review judged debatable is left
out of both profiles, D-17). These are the profiles behind the DM-6 test result; they are not tutors who used the app.
"""

from __future__ import annotations

from functools import lru_cache

from tutor_coach.app import presentation as deck
from tutor_coach.components import profile_aggregator as pa
from tutor_coach.taxonomy import REPLY_DIMENSIONS, REPLY_WEAKNESSES, LabelReview

CLEAR = LabelReview("clear").value


def _profile(tutor_id: str, ids: list[str], labels: dict, review: dict) -> dict:
    drills = [pa.DrillEvidence(drill_id=i, shown=pa.reply_shown(
        {d: v for d, v in labels[i].items() if (review.get(i) or {}).get(d) == CLEAR})) for i in ids]
    return pa.run(pa.Input(tutor_id=tutor_id, drills=drills)).model_dump(mode="json")


@lru_cache(maxsize=1)
def load() -> dict[str, dict]:
    """assessment id -> {id, tutor, set, system (profile from the scorer's labels), human (profile from human labels),
    replies: item id -> {history, reply, system labels, human labels, left_out dimensions}}; empty when a file is missing."""
    human, scorer, review = deck._reply_labels()
    sets = deck._rows("profile_assessments_test.jsonl")
    dialogues = {r["item_id"]: r for r in deck._rows("replies_test.jsonl")}
    if not (human and scorer and review and sets):
        return {}
    out = {}
    for a in sets:
        ids = [i for i in (f'{d}#{a["tutor"]}' for d in a["item_ids"]) if i in scorer and i in human]
        replies = {}
        for i in ids:
            d = dialogues[i.split("#")[0]]
            text = next(x["response"] for x in d["responses"] if x["tutor"] == a["tutor"])
            replies[i] = {"history": d["history"], "reply": text, "system": scorer[i], "human": human[i],
                          "left_out": [dim for dim in REPLY_DIMENSIONS if (review.get(i) or {}).get(dim) != CLEAR]}
        out[a["assessment_id"]] = {"id": a["assessment_id"], "tutor": a["tutor"],
                                   "set": int(a["assessment_id"].rsplit("_", 1)[1]) + 1,
                                   "system": _profile(a["assessment_id"], ids, scorer, review),
                                   "human": _profile(a["assessment_id"], ids, human, review), "replies": replies}
    return out


def flags(profile: dict) -> dict[str, str | None]:
    """Reply weakness -> flag."""
    by = {w["weakness"]: w["flag"] for w in profile["weaknesses"]}
    return {w: by[w] for w in REPLY_WEAKNESSES}
