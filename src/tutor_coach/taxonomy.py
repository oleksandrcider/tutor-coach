"""Typed label sets loaded from data/taxonomy.yaml (the single source of truth — AGENTS.md)."""

from __future__ import annotations

from pathlib import Path
from typing import Literal

import yaml

ROOT = Path(__file__).resolve().parents[2]
TAXONOMY = yaml.safe_load((ROOT / "data" / "taxonomy.yaml").read_text(encoding="utf-8"))

GRADED_ERRORS: tuple[str, ...] = tuple(TAXONOMY["error_type"]["graded"])
DIAGNOSIS_WEAKNESSES: tuple[str, ...] = tuple(TAXONOMY["weaknesses"]["diagnosis"])
NO_WEAKNESS: str = TAXONOMY["weaknesses"]["none"]

# Literal[...] built from the YAML so pydantic validates and JSON schemas enumerate the exact strings.
ErrorType = Literal[GRADED_ERRORS]                          # type: ignore[valid-type]
ParsedErrorType = Literal[(*GRADED_ERRORS, "unclear")]      # type: ignore[valid-type]
Weakness = Literal[(*DIAGNOSIS_WEAKNESSES, NO_WEAKNESS)]    # type: ignore[valid-type]


def weakness_for(error_type: str) -> str:
    return f"misdiagnoses:{error_type}"


ERROR_DESCRIPTIONS: dict[str, str] = TAXONOMY["error_type"]["descriptions"]
assert set(ERROR_DESCRIPTIONS) == set(GRADED_ERRORS), "taxonomy.yaml: one description per graded error type"
