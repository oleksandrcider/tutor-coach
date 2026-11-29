"""The drill form (D-5) must guide how tutors write without revealing taxonomy labels."""

from __future__ import annotations

import re
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
FORM = yaml.safe_load((ROOT / "src" / "tutor_coach" / "drill_form.yaml").read_text(encoding="utf-8"))
TAXONOMY = yaml.safe_load((ROOT / "data" / "taxonomy.yaml").read_text(encoding="utf-8"))


def test_form_has_the_four_questions_in_order():
    assert [q["id"] for q in FORM["questions"]] == ["mistake", "why", "next_step", "reply"]


def test_form_wording_does_not_leak_labels():
    text = " ".join(f"{q['text']} {q['help']}" for q in FORM["questions"]).lower()
    labels = (TAXONOMY["error_type"]["graded"] + TAXONOMY["error_type"]["not_graded"]
              + TAXONOMY["strategy"]["labels"] + TAXONOMY["intention"]["labels"])
    # label names and their plain-word forms (e.g. "right-idea" -> "right idea", "ask_question" -> "ask question")
    leaks = [lab for lab in labels if re.search(r"\b" + re.escape(re.sub(r"[_-]", " ", lab)) + r"\b", text)]
    for word in ["guess", "careless", "misinterpret", "misunderst", "hint", "correct"]:
        if word in text:
            leaks.append(word)
    assert not leaks, f"drill form wording reveals labels: {leaks}"
