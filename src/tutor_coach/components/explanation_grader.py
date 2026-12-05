"""Explanation grader (DM-3): LLM judge comparing the tutor's explanation with the teachers' descriptions.

An LLM is needed because the comparison is about meaning: teachers and tutors describe the same mistake in very
different words ("Not every class is three hours long" vs "length of third class").
Verdicts come from data/taxonomy.yaml (explanation_verdict). Output is validated against the contract; on
invalid output the call is retried once, then an explicit error is returned (verdict None), never a guess.
"""

from __future__ import annotations

from pydantic import BaseModel, Field, create_model

from tutor_coach.llm import CONFIG, LLMError, load_prompt, model_for, structured_call
from tutor_coach.taxonomy import TAXONOMY, ExplanationVerdict
from tutor_coach.tracing import span

LABELS: list[str] = TAXONOMY["explanation_verdict"]
# What the LLM returns: rationale first, so the verdict follows from it.
Judgement = create_model("Judgement", rationale=(str, ...), verdict=(ExplanationVerdict, ...))


class Input(BaseModel):
    item_id: str
    problem: str
    steps: list[str]
    accepted_step: int = Field(description="the teachers' majority first wrong step (the step being explained)")
    explanation: str = Field(description="the tutor's explanation of what is wrong in that step")
    references: list[str] = Field(min_length=1, description="the teachers' descriptions of the mistake")


class Output(BaseModel):
    item_id: str
    verdict: ExplanationVerdict | None
    rationale: str
    error: str | None = None
    model: str
    prompt_version: str
    cost_usd: float = 0.0
    cached: bool = False


def message(inp: Input) -> str:
    steps = "\n".join(f"Step {i}: {s}" for i, s in enumerate(inp.steps))
    refs = "\n".join(f"- {r}" for r in inp.references)
    return (f"Problem:\n{inp.problem}\n\nStudent's solution:\n{steps}\n\nThe first wrong step: Step "
            f"{inp.accepted_step}\n\nTeachers' descriptions of the mistake:\n{refs}\n\n"
            f"Tutor's explanation:\n{inp.explanation}")


def run(inp: Input, model: str | None = None, prompt_version: str | None = None) -> Output:
    model = model or model_for("explanation_grader")
    prompt_version = prompt_version or CONFIG["prompts"]["explanation_grader"]
    system = load_prompt(prompt_version).replace("{labels}", ", ".join(LABELS))
    with span("explanation_grader", inp.item_id, model=model, prompt_version=prompt_version) as rec:
        try:
            res = structured_call(model=model, prompt_version=prompt_version, system=system, user=message(inp),
                                  output_model=Judgement, effort="low", max_tokens=2000)
        except LLMError as e:
            rec.update(status="error", error=str(e))
            return Output(item_id=inp.item_id, verdict=None, rationale="", error=str(e), model=model,
                          prompt_version=prompt_version)
        rec.update(verdict=res.output.verdict.value, input_tokens=res.input_tokens, output_tokens=res.output_tokens,
                   cost_usd=res.cost_usd, served_model=res.model, cached=res.cached)
        return Output(item_id=inp.item_id, verdict=res.output.verdict, rationale=res.output.rationale,
                      model=res.model, prompt_version=prompt_version, cost_usd=res.cost_usd, cached=res.cached)
