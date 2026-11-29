"""Profile aggregator (DM-6): turns graded drills into a ranked list of diagnosis weaknesses with evidence.

Deterministic rule (D-4, k = 3): a weakness "misdiagnoses:X" is reported when the tutor's diagnosis was wrong
on at least k drills whose expert error type is X. Weaknesses are ranked by error rate on X, then count.
The top weakness is the first one if it is strictly ahead; a tie or no qualifying weakness gives "none".
Every weakness carries the tutor's own answers as evidence (over-trust mitigation in the requirements).
"""

from __future__ import annotations

from collections import defaultdict

from pydantic import BaseModel, Field

from tutor_coach.components.error_grader import Verdict
from tutor_coach.taxonomy import GRADED_ERRORS, NO_WEAKNESS, ErrorType, Weakness, weakness_for
from tutor_coach.tracing import span

K_MIN_OCCURRENCES = 3  # D-4


class GradedDrill(BaseModel):
    conv_id: str
    true_error_type: ErrorType          # primary expert label of the drill
    verdict: Verdict
    tutor_why: str = ""


class Evidence(BaseModel):
    conv_id: str
    tutor_why: str


class WeaknessEntry(BaseModel):
    weakness: Weakness
    wrong: int
    drills: int
    rate: float
    evidence: list[Evidence]


class Input(BaseModel):
    tutor_id: str
    drills: list[GradedDrill] = Field(min_length=1)


class Output(BaseModel):
    tutor_id: str
    top_weakness: Weakness
    ranked: list[WeaknessEntry]          # all types with >= 1 misdiagnosis, best first
    overall_error_rate: float
    unclear: int
    rationale: str


def run(inp: Input) -> Output:
    with span("profile_aggregator", inp.tutor_id, drills=len(inp.drills)) as rec:
        total, wrong, evidence = defaultdict(int), defaultdict(int), defaultdict(list)
        for d in inp.drills:
            if d.verdict == "unclear":
                continue
            total[d.true_error_type] += 1
            if d.verdict == "wrong":
                wrong[d.true_error_type] += 1
                evidence[d.true_error_type].append(Evidence(conv_id=d.conv_id, tutor_why=d.tutor_why))
        ranked = sorted(
            (WeaknessEntry(weakness=weakness_for(e), wrong=wrong[e], drills=total[e],
                           rate=round(wrong[e] / total[e], 3), evidence=evidence[e])
             for e in GRADED_ERRORS if wrong[e] > 0),
            key=lambda w: (-w.rate, -w.wrong, w.weakness))
        qualifying = [w for w in ranked if w.wrong >= K_MIN_OCCURRENCES]
        if qualifying and (len(qualifying) == 1 or (qualifying[0].rate, qualifying[0].wrong)
                           != (qualifying[1].rate, qualifying[1].wrong)):
            top = qualifying[0].weakness
            why = (f"{top}: wrong on {qualifying[0].wrong} of {qualifying[0].drills} drills "
                   f"(rate {qualifying[0].rate:.0%}), the highest rate with at least {K_MIN_OCCURRENCES} misdiagnoses")
        elif qualifying:
            top, why = NO_WEAKNESS, "two weaknesses are tied; no single top weakness"
        else:
            top, why = NO_WEAKNESS, f"no error type was misdiagnosed {K_MIN_OCCURRENCES} or more times"
        graded = sum(total.values())
        rec["top_weakness"] = top
        return Output(tutor_id=inp.tutor_id, top_weakness=top, ranked=ranked,
                      overall_error_rate=round(sum(wrong.values()) / graded, 3) if graded else 0.0,
                      unclear=sum(d.verdict == "unclear" for d in inp.drills), rationale=why)
