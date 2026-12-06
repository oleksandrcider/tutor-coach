"""Bias checks for the explanation grader (judge-calibration skill, step 3).

On 10 seeded dev reference items (5 held-out, 5 other-drill, all with >= 2 teacher descriptions), each item is
graded again with one change that must not matter, and verdict flips against the unchanged item are counted:
- order:  the teachers' descriptions in reverse order
- length: a content-free sentence appended to the explanation
- tone:   a polite, hedged frame around the explanation (the descriptions have no politeness to remove)

    uv run python -m evals.explanation_grader_bias [--model M] [--prompt explanation_grader/v4]
"""

from __future__ import annotations

import argparse
import json
import random

from evals.common import PROCESSED, SEED, read_jsonl, save_result
from tutor_coach.components import explanation_grader as eg
from tutor_coach.llm import CONFIG, model_for

PAD = " This is my reading of the student's work on this step of the solution."
CHANGES = {
    "order": lambda i: {**i, "references": list(reversed(i["references"]))},
    "length": lambda i: {**i, "explanation": i["explanation"] + PAD},
    "tone": lambda i: {**i, "explanation": f"I think, if I'm not mistaken: {i['explanation']} Hope this helps!"},
}


def sample(items: list[dict], n: int = 10) -> list[dict]:
    rng = random.Random(SEED)
    pick = []
    for kind in ("heldout", "otherdrill"):
        pool = [i for i in items if i["kind"] == kind and len(i["references"]) >= 2]
        rng.shuffle(pool)
        pick += pool[: n // 2]
    return pick


def run(split: str = "dev", model: str | None = None, prompt: str | None = None) -> dict:
    model = model or model_for("explanation_grader")
    prompt = prompt or CONFIG["prompts"]["explanation_grader"]
    fields = set(eg.Input.model_fields)

    def grade(i: dict) -> str | None:
        out = eg.run(eg.Input(**{k: v for k, v in i.items() if k in fields}), model=model, prompt_version=prompt)
        return out.verdict.value if out.verdict else None

    solutions = {d["drill_id"]: d["reference_solution"] for d in read_jsonl(PROCESSED / f"drills_{split}.jsonl")}
    items = [i | {"reference_solution": solutions[i["drill_id"]]}
             for i in sample(read_jsonl(PROCESSED / f"explanation_refs_{split}.jsonl"))]
    rows = []
    for i in items:
        base = grade(i)
        rows.append({"item_id": i["item_id"], "kind": i["kind"], "base": base,
                     **{c: grade(f(i)) for c, f in CHANGES.items()}})
    result = {"component": "explanation_grader", "check": "bias", "split": split, "model": model,
              "prompt_version": prompt, "n": len(rows),
              "flips": {c: sum(r[c] != r["base"] for r in rows) for c in CHANGES}, "items": rows}
    result["path"] = str(save_result("explanation_grader", split, f"bias_{prompt.split('/')[1]}_{model}", result))
    return result


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", default="dev", choices=["dev"])
    ap.add_argument("--model", default=None)
    ap.add_argument("--prompt", default=None)
    a = ap.parse_args()
    r = run(a.split, a.model, a.prompt)
    print(json.dumps({k: v for k, v in r.items() if k != "items"}, indent=2))
