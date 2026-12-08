"""Profile aggregator (DM-6): turn one tutor's per-drill evidence into ranked weaknesses. Deterministic, no LLM.

Each drill contributes, per weakness, True (shown), False (not shown) or None (not applicable). The rate of a
weakness is occurrences / opportunities (drills where it was applicable), with a 95% Wilson interval. Each weakness
gets a flag from data/taxonomy.yaml `profile_flag`:
- needs_work when the rate itself is at or above config `profile.needs_work_rate` (40%) and the weakness was shown
  in at least config `profile.min_occurrences` drills (3), so a short run can't flag on 1 of 1 or 2 of 5 (D-23);
- fine when the whole interval is below config `profile.bar` (40%, D-24; 30% under D-21);
- not_enough_evidence otherwise (more drills would tell).
Only needs_work counts as reported. Reported weaknesses are ranked by rate, then occurrences, then taxonomy order;
the top weakness is the first of them, or "none". The overall error rate (all occurrences / all opportunities) is
kept as context. D-21 replaced D-20's rule (k = 5 and rate above the overall rate), whose single top weakness
flipped on the sampling noise of 20-drill assessments. D-23 (user, 2026-12-08) replaced D-21's needs_work test (whole
interval above the bar): with 20 drills that needed 11 of 20, so a tutor failing 40-50% of the time was never flagged.

Evidence comes from the feedback generator's output, so the rule "the explanation counts only when the step is
right" lives in one place:
- misses_mistake: step verdict is wrong (every drill);
- misexplains_mistake: explanation verdict is different (only drills where the explanation was graded);
- reply weaknesses (S2): one per MRBench dimension, in taxonomy order; shown when the reply scorer rates that
  dimension "No" (D-11), not applicable when the reply wasn't scored.
"""

from __future__ import annotations

import math

from pydantic import BaseModel, Field, model_validator

from tutor_coach.components import feedback_generator
from tutor_coach.llm import CONFIG
from tutor_coach.taxonomy import (
    DIAGNOSIS_WEAKNESSES,
    NO_WEAKNESS,
    REPLY_DIMENSIONS,
    REPLY_WEAKNESSES,
    TAXONOMY,
    ExplanationVerdict,
    ProfileFlag,
    ReplyLabel,
    StepVerdict,
)
from tutor_coach.tracing import span

WEAKNESSES: list[str] = DIAGNOSIS_WEAKNESSES + REPLY_WEAKNESSES
MISSES, MISEXPLAINS = DIAGNOSIS_WEAKNESSES
assert len(REPLY_DIMENSIONS) == len(REPLY_WEAKNESSES), "data/taxonomy.yaml: one reply weakness per dimension"
REPLY_WEAKNESS_OF: dict[str, str] = dict(zip(REPLY_DIMENSIONS, REPLY_WEAKNESSES, strict=True))
WEAK_REPLY_LABEL = ReplyLabel(TAXONOMY["reply_quality"]["labels"][-1])   # "No": the only weak rating (D-11)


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


def reply_shown(labels: dict[str, str] | None) -> dict[str, bool | None]:
    """Reply weaknesses from one reply's ratings (dimension -> label); None for a dimension without a label, all None
    when the reply wasn't scored."""
    labels = labels or {}
    return {REPLY_WEAKNESS_OF[d]: (labels[d] == WEAK_REPLY_LABEL) if d in labels else None for d in REPLY_DIMENSIONS}


def evidence(fb: feedback_generator.Output) -> DrillEvidence:
    """Everything one drill says about the tutor: diagnosis and, when the reply was scored, reply quality."""
    diag = diagnosis_evidence(fb)
    return DrillEvidence(drill_id=fb.drill_id, shown=diag.shown | reply_shown(fb.reply_labels))


class Input(BaseModel):
    tutor_id: str
    drills: list[DrillEvidence]
    bar: float = Field(default=CONFIG["profile"]["bar"], gt=0, lt=1)
    needs_work_rate: float = Field(default=CONFIG["profile"]["needs_work_rate"], gt=0, le=1)
    min_occurrences: int = Field(default=CONFIG["profile"]["min_occurrences"], ge=1)

    @model_validator(mode="after")
    def unique(self) -> Input:
        ids = [d.drill_id for d in self.drills]
        if len(ids) != len(set(ids)):
            raise ValueError("a drill appears twice")
        if self.needs_work_rate < self.bar:
            raise ValueError("needs_work_rate is below the bar: a rate could be both needs_work and fine")
        return self


class WeaknessStat(BaseModel):
    weakness: str
    occurrences: int
    opportunities: int
    rate: float | None
    ci95: tuple[float, float] | None = Field(default=None, description="95% Wilson interval of the rate")
    flag: ProfileFlag | None = Field(default=None, description="rate and occurrences vs needs_work_rate and min_occurrences, interval vs the bar; "
                                                                "None when not applicable")
    reported: bool = Field(description="flag is needs_work")
    drill_ids: list[str] = Field(description="drills where it was shown: the evidence for the expert")


class Output(BaseModel):
    tutor_id: str
    top_weakness: str
    weaknesses: list[WeaknessStat]        # reported first (ranked), then the rest in taxonomy order
    overall_rate: float | None
    bar: float
    needs_work_rate: float
    min_occurrences: int
    n_drills: int
    rationale: str


def wilson(k: int, n: int, z: float = CONFIG["profile"]["z"]) -> tuple[float, float]:
    """95% Wilson score interval for k of n; sensible for small n and rates near 0 or 1."""
    p = k / n
    den = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / den
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return round(max(0.0, centre - half), 3), round(min(1.0, centre + half), 3)


def flag(k: int, n: int, ci: tuple[float, float], bar: float, needs_work_rate: float,
         min_occurrences: int) -> ProfileFlag:
    """needs_work on the rate itself, once shown in enough drills (D-23); fine only when the whole interval is below
    the bar (D-21)."""
    if k >= min_occurrences and k / n >= needs_work_rate:
        return ProfileFlag.needs_work
    return ProfileFlag.fine if ci[1] < bar else ProfileFlag.not_enough_evidence


def run(inp: Input) -> Output:
    with span("profile_aggregator", inp.tutor_id, n_drills=len(inp.drills), bar=inp.bar,
              needs_work_rate=inp.needs_work_rate, min_occurrences=inp.min_occurrences) as rec:
        stats = []
        for w in WEAKNESSES:
            seen = [(d.drill_id, d.shown[w]) for d in inp.drills if d.shown.get(w) is not None]
            hits = [i for i, s in seen if s]
            ci = wilson(len(hits), len(seen)) if seen else None
            f = (flag(len(hits), len(seen), ci, inp.bar, inp.needs_work_rate, inp.min_occurrences)
                 if ci else None)
            stats.append(WeaknessStat(weakness=w, occurrences=len(hits), opportunities=len(seen),
                                      rate=round(len(hits) / len(seen), 3) if seen else None, ci95=ci, flag=f,
                                      reported=f == ProfileFlag.needs_work, drill_ids=hits))
        total = sum(s.opportunities for s in stats)
        overall = round(sum(s.occurrences for s in stats) / total, 3) if total else None
        ranked = sorted((s for s in stats if s.reported), key=lambda s: (-s.rate, -s.occurrences,
                                                                         WEAKNESSES.index(s.weakness)))
        rest = [s for s in stats if not s.reported]
        unsure = [s.weakness for s in rest if s.flag == ProfileFlag.not_enough_evidence]
        if ranked:
            t = ranked[0]
            top = t.weakness
            rationale = (f"{top}: {t.occurrences} of {t.opportunities} drills ({t.rate:.0%}, 95% interval "
                         f"{t.ci95[0]:.0%}–{t.ci95[1]:.0%}), at or above {inp.needs_work_rate:.0%} and in at least "
                         f"{inp.min_occurrences} drills.")
        else:
            top = NO_WEAKNESS
            rationale = (f"No weakness is at or above {inp.needs_work_rate:.0%} in at least {inp.min_occurrences} "
                         f"drills.")
        if unsure:
            rationale += f" Not enough evidence yet for {len(unsure)} weakness{'es' if len(unsure) > 1 else ''}."
        rec.update(top_weakness=top, reported=[s.weakness for s in ranked], not_enough_evidence=unsure,
                   overall_rate=overall)
        return Output(tutor_id=inp.tutor_id, top_weakness=top, weaknesses=ranked + rest, overall_rate=overall,
                      bar=inp.bar, needs_work_rate=inp.needs_work_rate,
                      min_occurrences=inp.min_occurrences, n_drills=len(inp.drills), rationale=rationale)
