"""Reasoning parser (DM-2): maps the tutor's "why" answer to the error type the tutor believes.

LLM needed: tutors describe causes in open, varied language (a keyword rule reaches only 0.58 on simulated
answers). Classifies the tutor's belief, not the correct diagnosis — the grader compares the two.
"""

from __future__ import annotations

from pydantic import BaseModel, Field

from tutor_coach.llm import CONFIG, LLMError, load_prompt, model_for, structured_call
from tutor_coach.taxonomy import ParsedErrorType
from tutor_coach.tracing import span

PROMPT_VERSION = CONFIG["prompts"]["reasoning_parser"]  # selected version; override per call for iteration


class Turn(BaseModel):
    speaker: str
    text: str


class Input(BaseModel):
    answer_id: str
    lesson_topic: str
    history: list[Turn] = Field(min_length=1)
    mistake: str = ""
    why: str


class LLMOutput(BaseModel):
    """Schema sent to the model: rationale first, so the label follows the reasoning."""
    rationale: str
    error_type: ParsedErrorType


class Output(BaseModel):
    answer_id: str
    error_type: ParsedErrorType | None     # None only when the call failed (see error)
    rationale: str
    model: str
    prompt_version: str
    error: str | None = None
    input_tokens: int = 0
    output_tokens: int = 0
    cost_usd: float = 0.0


def user_message(inp: Input) -> str:
    convo = "\n".join(f"{t.speaker.capitalize()}: {t.text}" for t in inp.history)
    return (f"Lesson topic: {inp.lesson_topic}\n\nConversation (last line is the student's answer):\n{convo}\n\n"
            f"Tutor's answer to \"What did the student get wrong?\":\n{inp.mistake or '(blank)'}\n\n"
            f"Tutor's answer to \"Why do you think they made this mistake?\":\n{inp.why}")


def run(inp: Input, model: str | None = None, effort: str = "low", prompt_version: str | None = None) -> Output:
    model = model or model_for("reasoning_parser")
    pv = prompt_version or PROMPT_VERSION
    with span("reasoning_parser", inp.answer_id, model=model, prompt_version=pv) as rec:
        try:
            res = structured_call(model=model, prompt_version=pv, system=load_prompt(pv),
                                  user=user_message(inp), output_model=LLMOutput, effort=effort, max_tokens=2000)
        except LLMError as e:  # explicit error, never a guess (AGENTS.md)
            rec["error"] = str(e)
            return Output(answer_id=inp.answer_id, error_type=None, rationale="", model=model,
                          prompt_version=pv, error=str(e))
        rec.update(input_tokens=res.input_tokens, output_tokens=res.output_tokens, cached=res.cached,
                   error_type=res.output.error_type, served_model=res.model)
        return Output(answer_id=inp.answer_id, error_type=res.output.error_type, rationale=res.output.rationale,
                      model=res.model, prompt_version=pv, input_tokens=res.input_tokens,
                      output_tokens=res.output_tokens, cost_usd=res.cost_usd)
