"""Feedback generator (DM-5), v1: a fixed template filled from the drill and the graders' verdicts. No LLM.

Every sentence is either a template sentence with slots filled from the drill and the verdicts, or a verbatim
quote of the drill (the teachers' step and descriptions, the reference solution), so the feedback is faithful
and consistent with the graders by construction (AGENTS.md: a deterministic baseline before anything clever).

Rules:
- the explanation is graded only when the tutor picked the teachers' step; otherwise it explains another step
  and the feedback says so (NotGraded.step_wrong);
- the teachers' descriptions and the reference solution are shown after the tutor answered (DM, "What a tutor
  does in one drill"), whatever the verdicts.
"""

from __future__ import annotations

from pydantic import BaseModel, model_validator

from tutor_coach.components import explanation_grader, step_grader
from tutor_coach.taxonomy import ExplanationVerdict, NotGraded, StepVerdict
from tutor_coach.tracing import span

STEP_TITLE, EXPLANATION_TITLE, SOLUTION_TITLE = "Your step", "Your explanation", "Reference solution"
EXPLANATION_TEXT = {
    ExplanationVerdict.same: "Your explanation describes the same mistake as the teachers.",
    ExplanationVerdict.different: "Your explanation doesn't name the mistake the teachers describe, or doesn't "
                                  "name a specific mistake.",
    NotGraded.no_descriptions: "Not graded: no teacher described this mistake.",
    NotGraded.grader_error: "Not graded: the explanation couldn't be graded this time.",
}


class Input(BaseModel):
    drill: dict                                         # data/processed/drills_<split>.jsonl row
    step: step_grader.Output
    tutor_explanation: str
    explanation: explanation_grader.Output | None = None   # None when not graded (step wrong / no descriptions)

    @model_validator(mode="after")
    def consistent(self) -> Input:
        if self.step.accepted_step != self.drill["accepted_step"]:
            raise ValueError("step verdict belongs to another drill")
        return self


class Section(BaseModel):
    title: str
    lines: list[str]


class Output(BaseModel):
    drill_id: str
    step_verdict: StepVerdict
    explanation_verdict: ExplanationVerdict | None
    explanation_not_graded: NotGraded | None
    sections: list[Section]
    text: str                                           # markdown, for the UI
    version: str = "template/v1"


def explanation_status(inp: Input) -> tuple[ExplanationVerdict | None, NotGraded | None]:
    if inp.step.verdict != StepVerdict.correct:
        return None, NotGraded.step_wrong
    if not inp.drill["teacher_descriptions"]:
        return None, NotGraded.no_descriptions
    if inp.explanation is None or inp.explanation.verdict is None:
        return None, NotGraded.grader_error
    return inp.explanation.verdict, None


def step_lines(drill: dict, s: step_grader.Output) -> list[str]:
    acc, t = s.accepted_step, s.tutor_step
    marked = f"{s.teachers_on_accepted} of {s.n_teachers} teachers marked step {acc} as the first wrong step."
    if s.verdict == StepVerdict.correct:
        return [f"Right step. You picked step {t}; {marked}"]
    where = "earlier" if t < acc else "later"
    lines = [f"Not the first wrong step. You picked step {t}, {where} than the teachers' step; {marked}"]
    if s.matches_minority_teacher:
        k = sum(x == t for x in drill["teacher_steps"])
        lines.append(f"{k} of {s.n_teachers} teachers also picked step {t}, so your reading is defensible, but the "
                     "assessment uses the step most teachers chose.")
    lines.append(f'Step {acc}: "{drill["steps"][acc]}"')
    return lines


def solution_lines(drill: dict) -> list[str]:
    """Reference solution, verbatim, without its trailing bare-answer line (GSM8K style), then the answer."""
    lines = drill["reference_solution"].splitlines()
    if lines and lines[-1].strip() == drill["reference_answer"].strip():
        lines = lines[:-1]
    return [*lines, f"Answer: {drill['reference_answer']}"]


def run(inp: Input) -> Output:
    d = inp.drill
    with span("feedback_generator", d["drill_id"], prompt_version="template/v1") as rec:
        verdict, not_graded = explanation_status(inp)
        if not_graded == NotGraded.step_wrong:
            expl = [(f"Not graded: your explanation is about step {inp.step.tutor_step}, and the teachers "
                     f"described step {inp.step.accepted_step}.")]
        else:
            expl = [EXPLANATION_TEXT[verdict or not_graded]]
        expl.append(f'You wrote: "{inp.tutor_explanation}"')
        if d["teacher_descriptions"]:
            expl.append("What the teachers wrote:")
            expl += [f'- "{x}"' for x in d["teacher_descriptions"]]
        sections = [Section(title=STEP_TITLE, lines=step_lines(d, inp.step)),
                    Section(title=EXPLANATION_TITLE, lines=expl),
                    Section(title=SOLUTION_TITLE, lines=solution_lines(d))]
        text = "\n\n".join(f"**{s.title}**\n\n" + "\n".join(s.lines) for s in sections)
        rec.update(step_verdict=inp.step.verdict.value, explanation_verdict=verdict and verdict.value,
                   not_graded=not_graded and not_graded.value)
        return Output(drill_id=d["drill_id"], step_verdict=inp.step.verdict, explanation_verdict=verdict,
                      explanation_not_graded=not_graded, sections=sections, text=text)
