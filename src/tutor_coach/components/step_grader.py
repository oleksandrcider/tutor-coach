"""Step grader (DM-2): tutor's first-wrong-step pick vs the teachers' majority step (D-6). Deterministic, no LLM.

Only the majority step counts as correct. When the tutor picked a step that some (minority) teacher also chose,
the verdict is still "wrong" but `matches_minority_teacher` is set, so feedback can say so and the eval can
report how often that happens.
"""

from __future__ import annotations

from collections import Counter

from pydantic import BaseModel, model_validator

from tutor_coach.taxonomy import StepVerdict
from tutor_coach.tracing import span


class Input(BaseModel):
    drill: dict            # data/processed/drills_<split>.jsonl row
    tutor_step: int        # 0-based index into drill["steps"]

    @model_validator(mode="after")
    def step_in_range(self) -> Input:
        if not 0 <= self.tutor_step < len(self.drill["steps"]):
            raise ValueError(f"tutor_step {self.tutor_step} outside 0..{len(self.drill['steps']) - 1}")
        return self


class Output(BaseModel):
    verdict: StepVerdict
    accepted_step: int
    tutor_step: int
    distance: int                       # tutor_step - accepted_step (negative = too early)
    matches_minority_teacher: bool
    teachers_on_accepted: int
    n_teachers: int
    rationale: str


def run(inp: Input) -> Output:
    d, t = inp.drill, inp.tutor_step
    with span("step_grader", d["drill_id"]) as rec:
        acc = d["accepted_step"]
        votes = Counter(d["teacher_steps"])
        ok = t == acc
        minority = not ok and votes[t] > 0
        why = f"{votes[acc]} of {d['n_teachers']} teachers marked step {acc} as the first wrong step"
        if ok:
            rationale = f"Correct: {why}."
        elif minority:
            rationale = (f"Wrong under the majority rule: {why}; {votes[t]} teacher(s) also chose step {t}, "
                         "so this is a defensible but minority reading.")
        else:
            rationale = f"Wrong: {why}; no teacher chose step {t}."
        out = Output(verdict=StepVerdict.correct if ok else StepVerdict.wrong, accepted_step=acc, tutor_step=t,
                     distance=t - acc, matches_minority_teacher=minority, teachers_on_accepted=votes[acc],
                     n_teachers=d["n_teachers"], rationale=rationale)
        rec.update(verdict=out.verdict.value, minority=minority)
        return out
