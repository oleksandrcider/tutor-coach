"""Error-type grader (DM-3, diagnosis part): is the tutor's diagnosis acceptable for this conversation?

Deterministic: correct if the parsed error type is one any expert gave for the conversation (Q4 / T-1..T-5).
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from tutor_coach.taxonomy import ErrorType, ParsedErrorType
from tutor_coach.tracing import span

Verdict = Literal["correct", "wrong", "unclear"]


class Input(BaseModel):
    conv_id: str
    parsed_error_type: ParsedErrorType | None   # None = parser failed
    acceptable_error_types: list[ErrorType] = Field(min_length=1)


class Output(BaseModel):
    conv_id: str
    verdict: Verdict
    rationale: str


def run(inp: Input) -> Output:
    with span("error_grader", inp.conv_id) as rec:
        accepted = ", ".join(inp.acceptable_error_types)
        if inp.parsed_error_type in (None, "unclear"):
            verdict, why = "unclear", "the tutor's answer does not state a clear cause"
        elif inp.parsed_error_type in inp.acceptable_error_types:
            verdict, why = "correct", f"'{inp.parsed_error_type}' is accepted by an expert (accepted: {accepted})"
        else:
            verdict, why = "wrong", f"'{inp.parsed_error_type}' is not among the expert diagnoses ({accepted})"
        rec["verdict"] = verdict
        return Output(conv_id=inp.conv_id, verdict=verdict, rationale=why)
