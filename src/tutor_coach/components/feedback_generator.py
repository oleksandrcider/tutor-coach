"""Feedback generator (DM-5): tells the tutor, after each drill, how their answers compare with the teachers'.

Two versions, selected by `prompts.feedback_generator` in config.yaml:
- `feedback_generator/vN` (D-18): the whole text is written by an LLM from the drill, the teachers' annotations,
  the tutor's answers and the graders' verdicts. An LLM is needed because the text has to say how the tutor's
  explanation and reply differ from what the teachers describe, in words that fit this drill; a template can
  only state the verdict. The generator does not grade: the verdicts are inputs, and the structured verdict
  fields of the output are copied from them by code, never read back from the text. Output is validated; on
  invalid output the call is retried once, then an explicit error is returned (empty text), never a guess.
- `template/v1` (the DM-5 baseline): template sentences with slots filled from the drill and the verdicts, plus
  verbatim quotes, so it is faithful and consistent with the graders by construction. No LLM.

Rules (both versions):
- the explanation is graded only when the tutor picked the teachers' step; otherwise it explains another step
  (NotGraded.step_wrong);
- the reply is covered only when its ratings are given (reply scorer, S2).
"""

from __future__ import annotations

from collections import Counter

from pydantic import BaseModel, Field, create_model, model_validator

from tutor_coach.components import explanation_grader, reply_scorer, step_grader
from tutor_coach.llm import CONFIG, LLMError, load_prompt, model_for, structured_call
from tutor_coach.taxonomy import REPLY_DIMENSIONS, ExplanationVerdict, NotGraded, ReplyLabel, StepVerdict
from tutor_coach.tracing import span

TEMPLATE = "template/v1"
# What the LLM returns: the feedback text, nothing else.
Feedback = create_model("Feedback", text=(str, Field(min_length=1)))
NOT_GRADED_REASON = {
    NotGraded.step_wrong: "the tutor explained another step than the teachers' first wrong step",
    NotGraded.no_descriptions: "no teacher described this mistake",
    NotGraded.grader_error: "the explanation could not be graded this time",
}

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
    tutor_reply: str = ""
    reply: reply_scorer.Output | None = None               # None when the reply was not scored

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
    reply_labels: dict[str, ReplyLabel] | None = None   # copied from the reply scorer; None when not scored
    sections: list[Section] = []                        # template/v1 only
    text: str                                           # what the tutor reads; empty on error
    version: str = TEMPLATE                             # template/v1 or the prompt version
    model: str | None = None
    error: str | None = None
    cost_usd: float = 0.0
    cached: bool = False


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


def run_template(inp: Input) -> Output:
    d = inp.drill
    with span("feedback_generator", d["drill_id"], prompt_version=TEMPLATE) as rec:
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
        # The template text doesn't cover the reply (the app shows the ratings next to it); the labels are copied
        # so the profile gets the reply evidence whichever version is shown.
        return Output(drill_id=d["drill_id"], step_verdict=inp.step.verdict, explanation_verdict=verdict,
                      explanation_not_graded=not_graded, sections=sections, text=text,
                      reply_labels=inp.reply.labels if inp.reply else None)


def message(inp: Input) -> str:
    """Everything the generator may use: the drill, the teachers' annotations, the tutor's answers, the verdicts."""
    d, s = inp.drill, inp.step
    steps = "\n".join(f"Step {i}: {x}" for i, x in enumerate(d["steps"]))
    votes = ", ".join(f"step {k}: {v}" for k, v in sorted(Counter(d["teacher_steps"]).items()))
    notes = "\n".join(f"- {x}" for x in d["teacher_descriptions"]) or "(none)"
    verdict, not_graded = explanation_status(inp)
    if verdict:
        expl = f"{verdict.value}. Grader's reason: {inp.explanation.rationale}"
    else:
        expl = f"not graded ({NOT_GRADED_REASON[not_graded]})"
    parts = [f"Problem:\n{d['problem']}", f"Student's solution:\n{steps}"]
    if d.get("student_explanation"):
        parts.append(f"Student's explanation of the solution:\n{d['student_explanation']}")
    parts += [(f"Teachers: {s.n_teachers} teachers marked the first wrong step ({votes}). The first wrong step is "
              f"step {s.accepted_step}, the one most teachers marked."),
              f"Teachers' descriptions of the mistake:\n{notes}",
              f"Reference solution:\n{d['reference_solution']}",
              (f"Tutor's answers:\nFirst wrong step picked: step {s.tutor_step}\nExplanation of the mistake: "
              f"{inp.tutor_explanation}")]
    verdicts = f"Verdicts:\nStep: {s.verdict.value}\nExplanation: {expl}"
    if inp.reply is not None and inp.reply.labels:
        parts[-1] += f"\nReply to the student: {inp.tutor_reply}"
        ratings = "; ".join(f"{dim}: {inp.reply.labels[dim].value}" for dim in REPLY_DIMENSIONS)
        verdicts += f"\nReply: {ratings}"
        if inp.reply.rationale:
            verdicts += f". Scorer's reason: {inp.reply.rationale}"
    return "\n\n".join([*parts, verdicts])


def run(inp: Input, version: str | None = None, model: str | None = None, effort: str | None = None) -> Output:
    version = version or CONFIG["prompts"].get("feedback_generator", TEMPLATE)
    if version == TEMPLATE:
        return run_template(inp)
    model = model or model_for("feedback_generator")
    effort = effort or CONFIG.get("effort", {}).get("feedback_generator", "low")
    d = inp.drill
    verdict, not_graded = explanation_status(inp)
    fields = {"drill_id": d["drill_id"], "step_verdict": inp.step.verdict, "explanation_verdict": verdict,
                  "explanation_not_graded": not_graded, "reply_labels": inp.reply.labels if inp.reply else None,
                  "version": version, "model": model}
    with span("feedback_generator", d["drill_id"], model=model, prompt_version=version, effort=effort) as rec:
        rec.update(step_verdict=inp.step.verdict.value, explanation_verdict=verdict and verdict.value,
                   not_graded=not_graded and not_graded.value)
        try:
            res = structured_call(model=model, prompt_version=version, system=load_prompt(version),
                                  user=message(inp), output_model=Feedback, effort=effort,
                                  max_tokens=8000 if effort != "low" else 2000)
        except LLMError as e:
            rec.update(status="error", error=str(e))
            return Output(**fields, text="", error=str(e))
        rec.update(input_tokens=res.input_tokens, output_tokens=res.output_tokens, cost_usd=res.cost_usd,
                   served_model=res.model, cached=res.cached)
        return Output(**fields | {"model": res.model}, text=res.output.text.strip(), cost_usd=res.cost_usd,
                      cached=res.cached)
