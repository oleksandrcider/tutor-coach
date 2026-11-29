"""Feedback generator (DM-5, diagnosis part): tells the tutor how their diagnosis compares with the experts'.

Output = deterministic headline (from the grader's verdict) + explanation + the expert's reply to the student.
Only the explanation can come from an LLM; the verdict and the expert reply are copied, so they can't be wrong.

- `template(inp)` is the deterministic baseline: verdict + plain-language labels, nothing about the conversation.
- `run(inp)` asks an LLM for the explanation. LLM needed only if it makes feedback more useful than the template
  (refers to the tutor's own reasoning and this conversation) without losing faithfulness — measured in
  evals/feedback_generator.py. On LLM failure the template is returned with `error` set.
"""

from __future__ import annotations

from pydantic import BaseModel, Field

from tutor_coach.components.error_grader import Verdict
from tutor_coach.components.reasoning_parser import Turn
from tutor_coach.llm import CONFIG, LLMError, load_prompt, model_for, structured_call
from tutor_coach.taxonomy import ERROR_DESCRIPTIONS, ErrorType, ParsedErrorType
from tutor_coach.tracing import span

PROMPT_VERSION = CONFIG["prompts"]["feedback_generator"]
TEMPLATE_VERSION = "template/v1"
HEADLINES: dict[str, str] = {
    "correct": "Your diagnosis matches the experts.",
    "wrong": "Your diagnosis differs from the experts'.",
    "unclear": "Your answer didn't name one clear cause.",
}


class ExpertDecision(BaseModel):
    """One expert annotation with a graded error type (alternatives.jsonl / bridge_*.jsonl annotations)."""
    error_type: ErrorType
    strategy: str | None = None
    intention: str | None = None
    expert_reply: str


class Input(BaseModel):
    answer_id: str
    lesson_topic: str
    history: list[Turn] = Field(min_length=1)
    mistake: str = ""
    why: str
    parsed_error_type: ParsedErrorType | None
    verdict: Verdict
    experts: list[ExpertDecision] = Field(min_length=1)


class LLMOutput(BaseModel):
    feedback: str


class Output(BaseModel):
    answer_id: str
    verdict: Verdict
    headline: str
    feedback: str
    expert_reply: str
    expert_error_types: list[ErrorType]
    method: str                      # "template" or "llm"
    model: str | None
    prompt_version: str
    error: str | None = None
    input_tokens: int = 0
    output_tokens: int = 0
    cost_usd: float = 0.0


def _shown_expert(inp: Input) -> ExpertDecision:
    """The expert whose reply is shown: the one the tutor agreed with, else the first."""
    return next((e for e in inp.experts if e.error_type == inp.parsed_error_type), inp.experts[0])


def _experts_view(inp: Input) -> str:
    types = list(dict.fromkeys(e.error_type for e in inp.experts))
    return " Another expert saw it as: ".join(f"{ERROR_DESCRIPTIONS[t]}." for t in types)


def template(inp: Input) -> Output:
    shown = _shown_expert(inp)
    if inp.verdict == "correct":
        text = f"You said {ERROR_DESCRIPTIONS[inp.parsed_error_type]}, and an expert saw it the same way."
        others = [e.error_type for e in inp.experts if e.error_type != inp.parsed_error_type]
        if others:
            text += f" Another expert saw it as: {ERROR_DESCRIPTIONS[others[0]]}."
    elif inp.verdict == "wrong":
        text = f"You said {ERROR_DESCRIPTIONS[inp.parsed_error_type]}. The experts saw it as: {_experts_view(inp)}"
    else:
        text = f"The experts saw it as: {_experts_view(inp)}"
    return Output(answer_id=inp.answer_id, verdict=inp.verdict, headline=HEADLINES[inp.verdict], feedback=text,
                  expert_reply=shown.expert_reply, expert_error_types=[e.error_type for e in inp.experts],
                  method="template", model=None, prompt_version=TEMPLATE_VERSION)


def user_message(inp: Input) -> str:
    convo = "\n".join(f"{t.speaker.capitalize()}: {t.text}" for t in inp.history)
    experts = "\n".join(f"- error type: {e.error_type}; expert's reply to the student: \"{e.expert_reply}\""
                        for e in inp.experts)
    return (f"Lesson topic: {inp.lesson_topic}\n\nConversation (last line is the student's answer):\n{convo}\n\n"
            f"Tutor's answer to \"What did the student get wrong?\":\n{inp.mistake or '(blank)'}\n\n"
            f"Tutor's answer to \"Why do you think they made this mistake?\":\n{inp.why}\n\n"
            f"Tutor's diagnosis (error type): {inp.parsed_error_type or 'none stated'}\n"
            f"Verdict: {inp.verdict}\n\nExperts' diagnosis:\n{experts}")


def run(inp: Input, model: str | None = None, effort: str = "low", prompt_version: str | None = None) -> Output:
    model = model or model_for("feedback_generator")
    pv = prompt_version or PROMPT_VERSION
    base = template(inp)
    with span("feedback_generator", inp.answer_id, model=model, prompt_version=pv) as rec:
        try:
            res = structured_call(model=model, prompt_version=pv, system=load_prompt(pv), user=user_message(inp),
                                  output_model=LLMOutput, effort=effort, max_tokens=2000)
        except LLMError as e:  # explicit error; the faithful template is shown instead of a guess
            rec["error"] = str(e)
            return base.model_copy(update={"error": str(e)})
        rec.update(input_tokens=res.input_tokens, output_tokens=res.output_tokens, cached=res.cached,
                   verdict=inp.verdict, served_model=res.model)
        return base.model_copy(update={"feedback": res.output.feedback, "method": "llm", "model": res.model,
                                       "prompt_version": pv, "input_tokens": res.input_tokens,
                                       "output_tokens": res.output_tokens, "cost_usd": res.cost_usd})
