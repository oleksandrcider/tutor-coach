"""The two LLM judges behind DM-5 for generated feedback (D-18). Eval-side only: they never run in the app.

- verdict reader: sees only the feedback text and states the verdicts it conveys. Compared in code with the
  graders' verdicts the generator was given -> verdict consistency.
- faithfulness judge: sees the generator's sources and the text, lists the text's factual claims and marks each
  supported / unsupported -> faithfulness.

Both are calibrated on texts with known content (evals/feedback_judges_calibration.py) before their scores count.
Labels come from data/taxonomy.yaml; outputs are validated, and an invalid output is an explicit error.
"""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, create_model

from tutor_coach.components import feedback_generator as fg
from tutor_coach.llm import CONFIG, LLMError, load_prompt, model_for, structured_call
from tutor_coach.taxonomy import (
    READ_NOT_GRADED,
    READ_UNCLEAR,
    REPLY_DIMENSIONS,
    REPLY_WEAKNESSES,
    TAXONOMY,
    ClaimSupport,
    ReplyLabel,
)
from tutor_coach.tracing import span

STEP_LABELS = [*TAXONOMY["step_verdict"], READ_UNCLEAR]
EXPLANATION_LABELS = [*TAXONOMY["explanation_verdict"], READ_NOT_GRADED, READ_UNCLEAR]
# Reply weaknesses are listed in the taxonomy in the order of the dimensions they come from.
DIMENSION_FAILURE = {d: TAXONOMY["weakness_descriptions"][w] for d, w in zip(REPLY_DIMENSIONS, REPLY_WEAKNESSES,
                                                                              strict=True)}
StepRead = StrEnum("StepRead", {v: v for v in STEP_LABELS})
ExplanationRead = StrEnum("ExplanationRead", {v: v for v in EXPLANATION_LABELS})
Reading = create_model("Reading", step=(StepRead, ...), explanation=(ExplanationRead, ...),
                       **{d: (bool, ...) for d in REPLY_DIMENSIONS})


class Claim(BaseModel):
    claim: str
    support: ClaimSupport


class Claims(BaseModel):
    claims: list[Claim]


def expected_reading(inp: fg.Input) -> dict:
    """What a consistent feedback must convey: the graders' verdicts; a reply dimension is criticised iff "No"."""
    verdict, _ = fg.explanation_status(inp)
    labels = inp.reply.labels if inp.reply else None
    return {"step": inp.step.verdict.value, "explanation": verdict.value if verdict else READ_NOT_GRADED,
            **{d: bool(labels) and labels[d] == ReplyLabel.No for d in REPLY_DIMENSIONS}}


def read_verdicts(item_id: str, text: str, model: str | None = None, prompt: str | None = None,
                  effort: str | None = None) -> dict:
    """{"step", "explanation", <dimension>: bool, "error"} recovered from the text alone."""
    model = model or model_for("feedback_verdict_reader")
    prompt = prompt or CONFIG["prompts"]["feedback_verdict_reader"]
    effort = effort or CONFIG.get("effort", {}).get("feedback_verdict_reader", "low")
    system = (load_prompt(prompt).replace("{step_labels}", ", ".join(STEP_LABELS))
              .replace("{explanation_labels}", ", ".join(EXPLANATION_LABELS))
              .replace("{dimensions}", "\n".join(f"  - {d}: {t}" for d, t in DIMENSION_FAILURE.items())))
    with span("feedback_verdict_reader", item_id, model=model, prompt_version=prompt, effort=effort) as rec:
        try:
            res = structured_call(model=model, prompt_version=prompt, system=system,
                                  user=f"<feedback>\n{text}\n</feedback>", output_model=Reading, effort=effort,
                                  max_tokens=8000 if effort != "low" else 2000)
            out = res.output.model_dump(mode="json")
        except LLMError as e:
            rec.update(status="error", error=str(e))
            return {"error": str(e), "cost_usd": 0.0}
        rec.update(input_tokens=res.input_tokens, output_tokens=res.output_tokens, cost_usd=res.cost_usd,
                   cached=res.cached)
        return out | {"error": None, "cost_usd": res.cost_usd}


def judge_claims(item_id: str, sources: str, text: str, model: str | None = None, prompt: str | None = None,
                 effort: str | None = None) -> dict:
    """{"claims": [{"claim", "support"}], "error"} for one feedback against its sources."""
    model = model or model_for("feedback_faithfulness_judge")
    prompt = prompt or CONFIG["prompts"]["feedback_faithfulness_judge"]
    effort = effort or CONFIG.get("effort", {}).get("feedback_faithfulness_judge", "low")
    system = load_prompt(prompt).replace("{labels}", ", ".join(c.value for c in ClaimSupport))
    with span("feedback_faithfulness_judge", item_id, model=model, prompt_version=prompt, effort=effort) as rec:
        try:
            res = structured_call(model=model, prompt_version=prompt, system=system,
                                  user=f"<sources>\n{sources}\n</sources>\n\n<feedback>\n{text}\n</feedback>",
                                  output_model=Claims, effort=effort, max_tokens=12000 if effort != "low" else 4000)
        except LLMError as e:
            rec.update(status="error", error=str(e))
            return {"claims": [], "error": str(e), "cost_usd": 0.0}
        claims = [{"claim": c.claim, "support": c.support.value} for c in res.output.claims]
        rec.update(input_tokens=res.input_tokens, output_tokens=res.output_tokens, cost_usd=res.cost_usd,
                   cached=res.cached, n_claims=len(claims))
        return {"claims": claims, "error": None, "cost_usd": res.cost_usd}


def unsupported(judged: dict) -> list[str]:
    return [c["claim"] for c in judged["claims"] if c["support"] == ClaimSupport.unsupported.value]

