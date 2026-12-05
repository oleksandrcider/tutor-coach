"""Assessment flow for the web app: start or resume, answer a drill, finish with a profile.

Every answer goes through `tutor_coach.pipeline.run_drill`, so each drill is one trace (local + Langfuse metadata).
The final profile is `profile_aggregator.run` over the stored per-drill evidence, so drills are not graded twice.
Drills come only from the dev pool; test drills are never loaded here.
"""

from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path

from pydantic import BaseModel

from tutor_coach import pipeline
from tutor_coach.components import drill_selector as ds
from tutor_coach.components import profile_aggregator as pa
from tutor_coach.taxonomy import TAXONOMY

from .store import ROOT, Store

POOL = "dev"
POOL_PATH = ROOT / "data" / "processed" / f"drills_{POOL}.jsonl"
FULL_LENGTH = 20          # D-3
LENGTHS = (FULL_LENGTH, 5)   # full assessment, short demo run


class FlowError(ValueError):
    """A request that doesn't fit the assessment's state (wrong drill, already answered, bad input)."""


class Weakness(BaseModel):
    id: str
    name: str
    description: str


@lru_cache(maxsize=4)
def load_pool(path: Path = POOL_PATH) -> dict[str, dict]:
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    assert all(r["split"] == POOL for r in rows), "the app only serves dev drills"
    return {r["drill_id"]: r for r in rows}


def weakness(w: str) -> Weakness:
    """Display name and description for a taxonomy weakness id (descriptions live in data/taxonomy.yaml)."""
    return Weakness(id=w, name=w.replace("_", " ").capitalize(),
                    description=TAXONOMY.get("weakness_descriptions", {}).get(w, ""))


def tutor_id_for(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", name.strip().lower()).strip("-")
    if not slug:
        raise FlowError("Enter your name or tutor ID.")
    return slug[:48]


class Assessments:
    def __init__(self, store: Store, pool: dict[str, dict] | None = None):
        self.store = store
        self.pool = pool if pool is not None else load_pool()

    # start / resume
    def start(self, name: str, n: int = FULL_LENGTH) -> dict:
        """Resume the tutor's unfinished assessment, or start a new one of n drills."""
        if n not in LENGTHS:
            raise FlowError(f"Assessment length must be one of {LENGTHS}.")
        tutor_id = tutor_id_for(name)
        self.store.upsert_tutor(tutor_id, name.strip())
        past = self.store.assessments(tutor_id)
        for a in past:
            if a["status"] == "in_progress":
                return a
        seen = [d for a in past for d in a["drill_ids"]]
        pool = list(self.pool.values())
        if len(pool) - len(set(seen)) < n:      # the pool is small (73 drills); allow repeats once it runs out
            seen = []
        sel = ds.run(ds.Input(pool=pool, n=n, seed=f"{tutor_id}#{len(past) + 1}", exclude=seen,
                              min_per_position=min(3, n // 3)))
        aid = self.store.create_assessment(tutor_id, POOL, sel.drill_ids, sel.model_dump())
        return self.store.assessment(aid)

    def get(self, assessment_id: int) -> dict:
        a = self.store.assessment(assessment_id)
        if a is None:
            raise FlowError("No such assessment.")
        return a

    def answered(self, assessment_id: int) -> dict[str, dict]:
        return self.store.drills(assessment_id)

    def next_position(self, a: dict) -> int | None:
        """Position of the first unanswered drill, or None when all are answered."""
        done = self.store.drills(a["id"])
        return next((i for i, d in enumerate(a["drill_ids"]) if d not in done), None)

    def drill_at(self, a: dict, position: int) -> dict:
        if not 0 <= position < len(a["drill_ids"]):
            raise FlowError("No such drill in this assessment.")
        return self.pool[a["drill_ids"][position]]

    # answer
    def submit(self, assessment_id: int, position: int, step: int, explanation: str, reply: str
               ) -> pipeline.DrillResult:
        a = self.get(assessment_id)
        if a["status"] != "in_progress":
            raise FlowError("This assessment is finished.")
        drill = self.drill_at(a, position)
        if drill["drill_id"] in self.store.drills(assessment_id):
            raise FlowError("This drill is already answered.")
        explanation, reply = explanation.strip(), reply.strip()
        if not 0 <= step < len(drill["steps"]):
            raise FlowError("Pick the first wrong step.")
        if not explanation:
            raise FlowError("Say what is wrong in the step.")
        if not reply:
            raise FlowError("Write your reply to the student.")
        answer = pipeline.Answer(drill_id=drill["drill_id"], step=step, explanation=explanation, reply=reply)
        result = pipeline.run_drill(drill, answer, tutor_id=a["tutor_id"])
        self.store.save_drill(assessment_id, drill["drill_id"], position, step, explanation, reply,
                              result.model_dump(mode="json"))
        return result

    # finish
    def finish(self, assessment_id: int) -> dict:
        """Aggregate the profile once every drill is answered. Idempotent."""
        a = self.get(assessment_id)
        if a["status"] == "finished":
            return a["profile"]
        if self.next_position(a) is not None:
            raise FlowError("Answer every drill before finishing.")
        done = self.store.drills(assessment_id)
        evidence = [pa.DrillEvidence(**done[d]["result"]["evidence"]) for d in a["drill_ids"]]
        profile = pa.run(pa.Input(tutor_id=a["tutor_id"], drills=evidence)).model_dump(mode="json")
        self.store.finish(assessment_id, profile)
        return profile

    # expert
    def overview(self) -> list[dict]:
        """Every tutor with their latest assessment's status and top weakness."""
        rows = []
        for t in self.store.tutors():
            past = self.store.assessments(t["id"])
            latest = past[-1] if past else None
            done = len(self.store.drills(latest["id"])) if latest else 0
            rows.append({"tutor": t, "assessment": latest, "answered": done, "n_assessments": len(past),
                         "top_weakness": (latest["profile"]["top_weakness"]
                                          if latest and latest["profile"] else None)})
        return rows
