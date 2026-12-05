"""Blind LLM check of StepVerify's teacher annotations.

For each unique student solution, a model finds the first incorrect step (and picks an error category) WITHOUT
seeing any teacher's annotation. A teacher's step annotation counts as "likely correct" when it equals the
model's step. Where the first model's step matches no teacher, a second, stronger model answers blind too.
The step is objective (recompute and check); the category is not, so model-vs-teacher category agreement is
reported as agreement only, never as correctness.

    uv run python scripts/verify_stepverify.py --limit 8     # pilot: solutions with >= 2 teachers, seeded
    uv run python scripts/verify_stepverify.py               # all 612 (only after the pilot is reviewed)
"""

from __future__ import annotations

import argparse
import json
import random
import re
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Literal

from pydantic import BaseModel

from tutor_coach.llm import CONFIG, LLMError, load_prompt, model_for, structured_call

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw" / "stepverify" / "stepverify.json"
OUT = ROOT / "data" / "processed" / "stepverify_verification.jsonl"
PROMPT_VERSION = CONFIG["prompts"]["step_verifier"]
ROWS = json.loads(RAW.read_text(encoding="utf-8"))
CATEGORIES = tuple(sorted({r["error_category"] for r in ROWS}))   # exact strings from the data


class Verdict(BaseModel):
    what_is_wrong: str
    first_wrong_step: int
    error_category: Literal[CATEGORIES]   # type: ignore[valid-type]


def norm(s: str) -> str:
    return re.sub(r"\s+", " ", s.lower()).strip()


def message(r: dict) -> str:
    steps = "\n".join(f"Step {i}: {s.strip()}" for i, s in enumerate(r["student_incorrect_solution"]))
    return f"Problem:\n{r['problem']}\n\nReference solution:\n{r['reference_solution']}\n\nStudent's solution:\n{steps}"


def ask(r: dict, model: str) -> dict:
    try:
        res = structured_call(model=model, prompt_version=PROMPT_VERSION, system=load_prompt(PROMPT_VERSION),
                              user=message(r), output_model=Verdict, effort="low", max_tokens=3000)
    except LLMError as e:
        return {"error": str(e), "cost_usd": 0.0}
    return {**res.output.model_dump(), "cost_usd": res.cost_usd}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=None)
    args = ap.parse_args()
    groups: dict[str, list[dict]] = defaultdict(list)
    for r in ROWS:
        groups[norm(" ".join(r["student_incorrect_solution"]))].append(r)
    sols = list(groups.values())
    out_path = OUT
    if args.limit:
        multi = [g for g in sols if len(g) >= 2]
        sols = random.Random(20261129).sample(multi, args.limit)
        out_path = OUT.with_name(f"{OUT.stem}_n{args.limit}.jsonl")
    first, second = model_for("step_verifier"), model_for("step_verifier_adjudicator")
    with ThreadPoolExecutor(max_workers=8) as pool:
        v1 = list(pool.map(lambda g: ask(g[0], first), sols))
    need = [i for i, (g, v) in enumerate(zip(sols, v1, strict=True))
            if "error" in v or v["first_wrong_step"] not in {r["incorrect_index"] for r in g}]
    with ThreadPoolExecutor(max_workers=8) as pool:
        v2 = dict(zip(need, pool.map(lambda i: ask(sols[i][0], second), need), strict=True))

    out = []
    for i, g in enumerate(sols):
        a, b = v1[i], v2.get(i)
        steps = [v["first_wrong_step"] for v in (a, b) if v and "error" not in v]
        # consensus step: the first model's step if a teacher shares it; else both models agreeing; else none
        teacher_steps = {r["incorrect_index"] for r in g}
        if a.get("first_wrong_step") in teacher_steps:
            consensus, basis = a["first_wrong_step"], f"{first}+teacher"
        elif len(steps) == 2 and steps[0] == steps[1]:
            consensus, basis = steps[0], f"{first}+{second}"
        elif b and "error" not in b and b["first_wrong_step"] in teacher_steps:
            consensus, basis = b["first_wrong_step"], f"{second}+teacher"
        else:
            consensus, basis = None, "no agreement"
        out.append({
            "problem": g[0]["problem"], "n_teachers": len(g), "n_steps": len(g[0]["student_incorrect_solution"]),
            "teacher_steps": [r["incorrect_index"] for r in g], "teacher_categories": [r["error_category"] for r in g],
            "teacher_descriptions": [r["error_description"] for r in g],
            "models": {first: a, **({second: b} if b else {})},
            "consensus_step": consensus, "consensus_basis": basis,
            "teacher_step_likely_correct": [None if consensus is None else r["incorrect_index"] == consensus
                                            for r in g],
            "prompt_version": PROMPT_VERSION,
        })
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("".join(json.dumps(o, ensure_ascii=False, sort_keys=True) + "\n" for o in out),
                        encoding="utf-8")

    flags = [f for o in out for f in o["teacher_step_likely_correct"]]
    print(json.dumps({
        "solutions": len(out), "annotations": len(flags),
        "second_model_runs": len(need),
        "consensus_basis": Counter(o["consensus_basis"] for o in out),
        "teacher_annotations": {"likely_correct": flags.count(True), "likely_wrong": flags.count(False),
                                "undecided": flags.count(None)},
        "cost_usd": round(sum(v.get("cost_usd", 0) for v in v1) + sum(v.get("cost_usd", 0) for v in v2.values()), 3),
        "out": str(out_path.relative_to(ROOT)),
    }, indent=1, default=dict))


if __name__ == "__main__":
    main()
