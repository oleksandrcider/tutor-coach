"""Blind review of the teachers' notes used as explanation-grader references (D-14, S2 phase 3).

A stronger model than the grader checks each majority teacher note on its own: does it name a concrete error in
the marked step that is consistent with the reference solution? It sees the problem, the student's numbered
steps, the marked step, the reference solution and that one note; never the other notes, the reference items
or the grader's predictions, so the review can't favour the grader. The reviewer has no gold of its own (no
hand labels, D-8); its verdicts are reported with counts and reasons, next to the raw numbers.

    uv run python scripts/review_teacher_notes.py --split dev --limit 10   # pilot: seeded sample of dev notes
    uv run python scripts/review_teacher_notes.py --split dev              # all dev notes (after the pilot)
    uv run python scripts/review_teacher_notes.py --split test             # also writes test_reviews.sha256

Output: data/processed/teacher_note_review_<split>.jsonl (pilots go to the scratch file *_pilot.jsonl).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import random
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from pydantic import create_model

from tutor_coach.llm import CONFIG, LLMError, load_prompt, model_for, structured_call
from tutor_coach.taxonomy import TAXONOMY, NoteReview

ROOT = Path(__file__).resolve().parents[1]
PROCESSED = ROOT / "data" / "processed"
SEED = 20261129
ROLE = "teacher_note_reviewer"
LABELS: list[str] = TAXONOMY["teacher_note_review"]
Review = create_model("Review", rationale=(str, ...), verdict=(NoteReview, ...))


def notes(split: str) -> list[dict]:
    rows = []
    for line in (PROCESSED / f"drills_{split}.jsonl").read_text(encoding="utf-8").splitlines():
        d = json.loads(line)
        rows += [{"drill_id": d["drill_id"], "note": n, "drill": d} for n in dict.fromkeys(d["teacher_descriptions"])]
    return rows


def message(d: dict, note: str) -> str:
    steps = "\n".join(f"Step {i}: {s}" for i, s in enumerate(d["steps"]))
    return (f"Problem:\n{d['problem']}\n\nStudent's solution:\n{steps}\n\nMarked first wrong step: Step "
            f"{d['accepted_step']}\n\nReference solution:\n{d['reference_solution']}\n\nTeacher's note:\n{note}")


def review(row: dict, model: str, prompt_version: str) -> dict:
    system = load_prompt(prompt_version).replace("{labels}", ", ".join(LABELS))
    out = {"drill_id": row["drill_id"], "note": row["note"], "model": model, "prompt_version": prompt_version}
    try:
        res = structured_call(model=model, prompt_version=prompt_version, system=system,
                              user=message(row["drill"], row["note"]), output_model=Review, effort="medium",
                              max_tokens=3000)
    except LLMError as e:
        return out | {"verdict": None, "rationale": "", "error": str(e), "cost_usd": 0.0}
    return out | {"verdict": res.output.verdict.value, "rationale": res.output.rationale, "error": None,
                  "served_model": res.model, "cost_usd": res.cost_usd}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", default="dev", choices=["fewshot", "dev", "test"])
    ap.add_argument("--limit", type=int, default=None)
    args = ap.parse_args()
    model, prompt_version = model_for(ROLE), CONFIG["prompts"][ROLE]
    rows = notes(args.split)
    if args.limit:
        rows = random.Random(SEED).sample(rows, args.limit)
    with ThreadPoolExecutor(max_workers=6) as pool:
        out = list(pool.map(lambda r: review(r, model, prompt_version), rows))
    out.sort(key=lambda r: (r["drill_id"], r["note"]))
    name = f"teacher_note_review_{args.split}" + ("_pilot" if args.limit else "") + ".jsonl"
    text = "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in out)
    (PROCESSED / name).write_text(text, encoding="utf-8")
    if args.split == "test" and not args.limit:
        (PROCESSED / "test_reviews.sha256").write_text(f"{hashlib.sha256(text.encode()).hexdigest()}  {name}\n")
    print(json.dumps({"file": name, "n": len(out), "verdicts": Counter(r["verdict"] for r in out),
                      "cost_usd": round(sum(r["cost_usd"] for r in out), 4)}, default=str))


if __name__ == "__main__":
    main()
