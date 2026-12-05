"""Profile aggregator (DM-6): turn one tutor's per-drill evidence into ranked weaknesses. Deterministic, no LLM.

Each drill contributes, per weakness, True (shown), False (not shown) or None (not applicable). The rate of a
weakness is occurrences / opportunities (drills where it was applicable). The tutor's overall error rate is all
occurrences / all opportunities. A weakness is reported when it occurs in at least `min_occurrences` drills
(k = 3) and its rate exceeds the overall rate by more than `margin` (config `profile`); reported weaknesses are
ranked by rate, then occurrences, then taxonomy order. With none reported the top weakness is "none".

Diagnosis evidence comes from the feedback generator's output, so the rule "the explanation counts only when
the step is right" lives in one place:
- misses_mistake: step verdict is wrong (every drill);
- misexplains_mistake: explanation verdict is different (only drills where the explanation was graded).
"""

from __future__ import annotations

from pydantic import BaseModel, Field, model_validator

from tutor_coach.components import feedback_generator
from tutor_coach.llm import CONFIG
from tutor_coach.taxonomy import (
    DIAGNOSIS_WEAKNESSES,
    NO_WEAKNESS,
    REPLY_WEAKNESSES,
    ExplanationVerdict,
    StepVerdict,
)
from tutor_coach.tracing import span

WEAKNESSES: list[str] = DIAGNOSIS_WEAKNESSES + REPLY_WEAKNESSES
MISSES, MISEXPLAINS = DIAGNOSIS_WEAKNESSES


class DrillEvidence(BaseModel):
    drill_id: str
    shown: dict[str, bool | None] = Field(description="weakness -> shown in this drill; None = not applicable")

    @model_validator(mode="after")
    def known(self) -> DrillEvidence:
        unknown = set(self.shown) - set(WEAKNESSES)
        if unknown:
            raise ValueError(f"not in data/taxonomy.yaml weaknesses: {sorted(unknown)}")
        return self


def diagnosis_evidence(fb: feedback_generator.Output) -> DrillEvidence:
    expl = fb.explanation_verdict
    return DrillEvidence(drill_id=fb.drill_id, shown={
        MISSES: fb.step_verdict == StepVerdict.wrong,
        MISEXPLAINS: None if expl is None else expl == ExplanationVerdict.different})


class Input(BaseModel):
    tutor_id: str
    drills: list[DrillEvidence]
    min_occurrences: int = CONFIG["profile"]["min_occurrences"]
    margin: float = CONFIG["profile"]["margin"]

    @model_validator(mode="after")
    def unique(self) -> Input:
        ids = [d.drill_id for d in self.drills]
        if len(ids) != len(set(ids)):
            raise ValueError("a drill appears twice")
        return self


class WeaknessStat(BaseModel):
    weakness: str
    occurrences: int
    opportunities: int
    rate: float | None
    reported: bool
    drill_ids: list[str] = Field(description="drills where it was shown: the evidence for the expert")


class Output(BaseModel):
    tutor_id: str
    top_weakness: str
    weaknesses: list[WeaknessStat]        # reported first (ranked), then the rest in taxonomy order
    overall_rate: float | None
    n_drills: int
    rationale: str


def run(inp: Input) -> Output:
    with span("profile_aggregator", inp.tutor_id, n_drills=len(inp.drills)) as rec:
        stats = []
        for w in WEAKNESSES:
            seen = [(d.drill_id, d.shown[w]) for d in inp.drills if d.shown.get(w) is not None]
            hits = [i for i, s in seen if s]
            stats.append(WeaknessStat(weakness=w, occurrences=len(hits), opportunities=len(seen),
                                      rate=round(len(hits) / len(seen), 3) if seen else None, reported=False,
                                      drill_ids=hits))
        total = sum(s.opportunities for s in stats)
        overall = round(sum(s.occurrences for s in stats) / total, 3) if total else None
        for s in stats:
            s.reported = (s.occurrences >= inp.min_occurrences and s.rate is not None
                          and s.rate > overall + inp.margin)
        ranked = sorted((s for s in stats if s.reported), key=lambda s: (-s.rate, -s.occurrences,
                                                                         WEAKNESSES.index(s.weakness)))
        rest = [s for s in stats if not s.reported]
        if ranked:
            t = ranked[0]
            top = t.weakness
            rationale = (f"{top}: {t.occurrences} of {t.opportunities} drills ({t.rate:.0%}), above the overall "
                         f"error rate of {overall:.0%}.")
        else:
            top = NO_WEAKNESS
            rationale = (f"No weakness occurs in at least {inp.min_occurrences} drills at a rate above the overall "
                         f"error rate" + (f" of {overall:.0%}." if overall is not None else "."))
        rec.update(top_weakness=top, reported=[s.weakness for s in ranked], overall_rate=overall)
        return Output(tutor_id=inp.tutor_id, top_weakness=top, weaknesses=ranked + rest, overall_rate=overall,
                      n_drills=len(inp.drills), rationale=rationale)
