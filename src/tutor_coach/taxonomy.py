"""Label sets from data/taxonomy.yaml, the single source of truth (AGENTS.md). Never hard-code label strings."""

from __future__ import annotations

from enum import StrEnum
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
TAXONOMY = yaml.safe_load((ROOT / "data" / "taxonomy.yaml").read_text(encoding="utf-8"))

StepVerdict = StrEnum("StepVerdict", {v: v for v in TAXONOMY["step_verdict"]})
ExplanationVerdict = StrEnum("ExplanationVerdict", {v: v for v in TAXONOMY["explanation_verdict"]})
ErrorPosition = StrEnum("ErrorPosition", {v: v for v in TAXONOMY["error_position"]})
NotGraded = StrEnum("NotGraded", {v: v for v in TAXONOMY["explanation_not_graded"]})
DIAGNOSIS_WEAKNESSES: list[str] = TAXONOMY["weaknesses"]["diagnosis"]
REPLY_WEAKNESSES: list[str] = TAXONOMY["weaknesses"]["reply"]
NO_WEAKNESS: str = TAXONOMY["weaknesses"]["none"]
