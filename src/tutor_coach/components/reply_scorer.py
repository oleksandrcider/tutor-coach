"""Reply scorer (DM-4): LLM judge rating a tutor's reply on MRBench's four dimensions.

An LLM is needed because reply quality is about meaning: whether a reply identifies and locates the student's
mistake, and guides and tells the student what to do next, can't be read off keywords.
Dimensions and labels come from data/taxonomy.yaml (reply_quality). One call per reply, or, when the prompt
version is a folder with one file per dimension (v14+), one call per dimension. Output is validated against the
contract; on invalid output the call is retried once, then an explicit error is returned (labels None), never a
guess. In per-dimension mode one failed dimension makes the whole reply an error.

Context, one of:
- dialogue: the conversation before the reply, as MRBench's annotators saw it (calibration on MRBench);
- drill: problem, numbered steps and the student's explanation, as a tutor in the app sees it (D-10).

Optional: a correct reference solution (MRBench ground truth or the linked StepVerify drill's), sent only when
the prompt version asks for it (v4+), so the judge can check the math instead of solving the problem itself.
Some MRBench dialogues have none; the reply is then scored without it.
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor

from pydantic import BaseModel, Field, create_model, model_validator

from tutor_coach.llm import CONFIG, ROOT, LLMError, load_prompt, model_for, structured_call
from tutor_coach.taxonomy import REPLY_DIMENSIONS, TAXONOMY, ReplyLabel
from tutor_coach.tracing import span

LABELS: list[str] = TAXONOMY["reply_quality"]["labels"]
# What the LLM returns: rationale first, then one label per dimension.
Rating = create_model("Rating", rationale=(str, ...), **{d: (ReplyLabel, ...) for d in REPLY_DIMENSIONS})
# Per-dimension mode: one rationale and one label per call.
DimensionRating = create_model("DimensionRating", rationale=(str, ...), label=(ReplyLabel, ...))


class Input(BaseModel):
    item_id: str
    reply: str = Field(min_length=1, description="the tutor's reply to the student")
    dialogue: str | None = Field(default=None, description="the conversation before the reply (MRBench)")
    problem: str | None = None
    steps: list[str] | None = None
    student_explanation: str | None = None
    reference_solution: str | None = Field(default=None, description="a correct solution, when one is known")

    @model_validator(mode="after")
    def one_context(self) -> Input:
        drill = self.problem is not None and self.steps is not None
        if (self.dialogue is not None) == drill:
            raise ValueError("give either a dialogue or a drill (problem and steps)")
        return self


class Output(BaseModel):
    item_id: str
    labels: dict[str, ReplyLabel] | None      # dimension -> label; None on error
    rationale: str
    error: str | None = None
    model: str
    prompt_version: str
    cost_usd: float = 0.0
    cached: bool = False


def uses_reference(system: str) -> bool:
    return "reference solution" in system.lower()


def message(inp: Input, with_reference: bool = False) -> str:
    if inp.dialogue is not None:
        context = f"<dialogue>\n{inp.dialogue}\n</dialogue>"
    else:
        steps = "\n".join(f"Step {i}: {s}" for i, s in enumerate(inp.steps))
        context = f"Problem:\n{inp.problem}\n\nStudent's solution:\n{steps}"
        if inp.student_explanation:
            context += f"\n\nStudent's explanation of the solution:\n{inp.student_explanation}"
    if with_reference and inp.reference_solution:
        context += f"\n\n<reference_solution>\n{inp.reference_solution}\n</reference_solution>"
    return f"{context}\n\n<reply>\n{inp.reply}\n</reply>"


def per_dimension(prompt_version: str) -> bool:
    """A prompt version that is a folder (prompts/reply_scorer/vN/<dimension>.md) means one call per dimension."""
    return (ROOT / "prompts" / prompt_version).is_dir()


def _run_per_dimension(inp: Input, model: str, prompt_version: str, effort: str, repeat: int) -> Output:
    def one(d: str):
        system = load_prompt(f"{prompt_version}/{d}").replace("{labels}", ", ".join(LABELS)).replace("{dimension}", d)
        return structured_call(model=model, prompt_version=prompt_version, system=system,
                               user=message(inp, uses_reference(system)), output_model=DimensionRating, effort=effort,
                               max_tokens=8000 if effort != "low" else 2000, repeat=repeat)

    with span("reply_scorer", inp.item_id, model=model, prompt_version=prompt_version, effort=effort, repeat=repeat,
              per_dimension=True) as rec:
        try:
            with ThreadPoolExecutor(max_workers=len(REPLY_DIMENSIONS)) as pool:
                res = dict(zip(REPLY_DIMENSIONS, pool.map(one, REPLY_DIMENSIONS), strict=True))
        except LLMError as e:
            rec.update(status="error", error=str(e))
            return Output(item_id=inp.item_id, labels=None, rationale="", error=str(e), model=model,
                          prompt_version=prompt_version)
        labels = {d: r.output.label for d, r in res.items()}
        cost = sum(r.cost_usd for r in res.values())
        rec.update(labels={d: v.value for d, v in labels.items()}, cost_usd=cost,
                   input_tokens=sum(r.input_tokens for r in res.values()),
                   output_tokens=sum(r.output_tokens for r in res.values()),
                   served_model=res[REPLY_DIMENSIONS[0]].model, cached=all(r.cached for r in res.values()))
        return Output(item_id=inp.item_id, labels=labels,
                      rationale="\n".join(f"{d}: {r.output.rationale}" for d, r in res.items()),
                      model=res[REPLY_DIMENSIONS[0]].model, prompt_version=prompt_version, cost_usd=cost,
                      cached=all(r.cached for r in res.values()))


def run(inp: Input, model: str | None = None, prompt_version: str | None = None, effort: str | None = None,
        repeat: int = 0) -> Output:
    model = model or model_for("reply_scorer")
    prompt_version = prompt_version or CONFIG["prompts"]["reply_scorer"]
    effort = effort or CONFIG.get("effort", {}).get("reply_scorer", "low")
    if per_dimension(prompt_version):
        return _run_per_dimension(inp, model, prompt_version, effort, repeat)
    system = (load_prompt(prompt_version).replace("{labels}", ", ".join(LABELS))
              .replace("{dimensions}", ", ".join(REPLY_DIMENSIONS)))
    with span("reply_scorer", inp.item_id, model=model, prompt_version=prompt_version, effort=effort, repeat=repeat,
              with_reference=bool(uses_reference(system) and inp.reference_solution)) as rec:
        try:
            res = structured_call(model=model, prompt_version=prompt_version, system=system, user=message(inp, uses_reference(system)),
                                  output_model=Rating, effort=effort, max_tokens=8000 if effort != "low" else 2000,
                                  repeat=repeat)
        except LLMError as e:
            rec.update(status="error", error=str(e))
            return Output(item_id=inp.item_id, labels=None, rationale="", error=str(e), model=model,
                          prompt_version=prompt_version)
        labels = {d: getattr(res.output, d) for d in REPLY_DIMENSIONS}
        rec.update(labels={d: v.value for d, v in labels.items()}, input_tokens=res.input_tokens,
                   output_tokens=res.output_tokens, cost_usd=res.cost_usd, served_model=res.model, cached=res.cached)
        return Output(item_id=inp.item_id, labels=labels, rationale=res.output.rationale, model=res.model,
                      prompt_version=prompt_version, cost_usd=res.cost_usd, cached=res.cached)
