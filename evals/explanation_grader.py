"""Eval for explanation_grader (DM-3). Gold from teachers' annotations only (D-8):
data/processed/explanation_refs_<split>.jsonl
- heldout: one majority teacher's description graded against the others -> must not be "different"
- otherdrill: a description of another drill's mistake (same error category) -> must be "different"

Metrics (component-eval references/metrics.md):
- false_penalty = heldout judged "different" / heldout            (target <= 10%, required)
- detection     = otherdrill judged "different" / otherdrill      (target >= 80%, proposed)
- verdict distribution per kind, errors, cost; 95% bootstrap CIs
Baselines: "always same"; word overlap with the references, threshold picked on the same items (optimistic).

    uv run python -m evals.run explanation_grader --limit 10      # pilot: balanced seeded sample
    uv run python -m evals.run explanation_grader --reviewed      # D-14: without notes the blind review marks invalid

Reviewed items (D-14, data/processed/teacher_note_review_<split>.jsonl): a held-out item whose explanation is an
invalid note is removed; invalid notes are removed from every item's references; an item left without references
is removed. The rule is applied to all items, blind to the grader's predictions.
"""

from __future__ import annotations

import random
import re
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

from evals.common import PROCESSED, SEED, bootstrap_ci, read_jsonl, save_result
from tutor_coach.components import explanation_grader as eg
from tutor_coach.llm import CONFIG, model_for
from tutor_coach.taxonomy import ExplanationVerdict, NoteReview

DIFFERENT = ExplanationVerdict.different.value
STOP = {
    "the",
    "a",
    "an",
    "and",
    "or",
    "of",
    "to",
    "in",
    "on",
    "for",
    "is",
    "are",
    "was",
    "were",
    "be",
    "it",
    "its",
    "this",
    "that",
    "with",
    "as",
    "at",
    "by",
    "from",
    "not",
    "no",
    "student",
    "students",
    "they",
    "their",
    "he",
    "she",
    "his",
    "her",
    "has",
    "have",
    "had",
    "did",
    "do",
    "does",
    "should",
    "need",
    "needs",
}


def content_words(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-z0-9]+", text.lower()) if w not in STOP and len(w) > 1}


def overlap(item: dict) -> float:
    a, b = content_words(item["explanation"]), content_words(" ".join(item["references"]))
    return len(a & b) / len(a) if a else 0.0


def rates(items: list[dict], said_different: list[bool]) -> dict:
    held = [d for i, d in zip(items, said_different, strict=True) if i["kind"] == "heldout"]
    other = [d for i, d in zip(items, said_different, strict=True) if i["kind"] == "otherdrill"]
    rate = lambda xs: round(sum(xs) / len(xs), 3) if xs else None
    return {
        "false_penalty": rate(held),
        "false_penalty_ci95": bootstrap_ci(rate, held) if held else None,
        "detection": rate(other),
        "detection_ci95": bootstrap_ci(rate, other) if other else None,
        "n_heldout": len(held),
        "n_otherdrill": len(other),
    }


def overlap_baseline(items: list[dict]) -> dict:
    scores = [overlap(i) for i in items]
    best = None
    for t in sorted(set(scores)) + [1.01]:
        r = rates(items, [s < t for s in scores])
        bal = ((1 - (r["false_penalty"] or 0)) + (r["detection"] or 0)) / 2
        if best is None or bal > best[0]:
            best = (bal, t, r)
    return {"threshold": round(best[1], 3), **{k: v for k, v in best[2].items() if not k.endswith("ci95")}}


def reviewed(items: list[dict], split: str) -> tuple[list[dict], dict]:
    """D-14: drop invalid teacher notes; returns the kept items and why the others were removed."""
    invalid = {(r["drill_id"], r["note"]) for r in read_jsonl(PROCESSED / f"teacher_note_review_{split}.jsonl")
               if r["verdict"] == NoteReview.invalid.value}
    kept, removed = [], Counter()
    for i in items:
        if i["kind"] == "heldout" and (i["drill_id"], i["explanation"]) in invalid:
            removed[f"{i['kind']}: explanation is an invalid note"] += 1
            continue
        refs = [r for r in i["references"] if (i["drill_id"], r) not in invalid]
        if not refs:
            removed[f"{i['kind']}: no valid reference left"] += 1
            continue
        kept.append(i | {"references": refs})
    return kept, {"n_raw": len(items), "n_kept": len(kept), "removed": dict(removed),
                  "items_with_fewer_references": sum(len(k["references"]) < len(i["references"])
                                                     for k in kept for i in items if i["item_id"] == k["item_id"])}


def sample(items: list[dict], limit: int) -> list[dict]:
    rng = random.Random(SEED)
    held = [i for i in items if i["kind"] == "heldout"]
    other = [i for i in items if i["kind"] == "otherdrill"]
    rng.shuffle(held)
    rng.shuffle(other)
    return held[: (limit + 1) // 2] + other[: limit // 2]


def run(
    split: str = "dev",
    model: str | None = None,
    limit: int | None = None,
    workers: int = 6,
    prompt: str | None = None,
    review: bool = False,
    effort: str | None = None,
    **_,
) -> dict:
    model = model or model_for("explanation_grader")
    prompt = prompt or CONFIG["prompts"]["explanation_grader"]
    items = read_jsonl(PROCESSED / f"explanation_refs_{split}.jsonl")
    review_stats = None
    if review:
        items, review_stats = reviewed(items, split)
    items = sample(items, limit) if limit else items
    solutions = {d["drill_id"]: d["reference_solution"] for d in read_jsonl(PROCESSED / f"drills_{split}.jsonl")}
    items = [i | {"reference_solution": solutions[i["drill_id"]]} for i in items]
    fields = set(eg.Input.model_fields)

    def grade(i: dict) -> eg.Output:
        return eg.run(
            eg.Input(**{k: v for k, v in i.items() if k in fields}), model=model, prompt_version=prompt, effort=effort
        )

    with ThreadPoolExecutor(max_workers=workers) as pool:
        outs = list(pool.map(grade, items))
    ok = [(i, o) for i, o in zip(items, outs, strict=True) if o.verdict is not None]
    result = {
        "component": "explanation_grader",
        "split": split,
        "model": model,
        "prompt_version": prompt,
        "effort": effort or CONFIG.get("effort", {}).get("explanation_grader", "low"),
        "n": len(items),
        "reviewed": review_stats,
        "errors": len(items) - len(ok),
        **rates([i for i, _ in ok], [o.verdict.value == DIFFERENT for _, o in ok]),
        "verdicts_by_kind": {
            k: dict(Counter(o.verdict.value for i, o in ok if i["kind"] == k))
            for k in ("heldout", "otherdrill")
        },
        "baseline_always_same": {"false_penalty": 0.0, "detection": 0.0},
        "baseline_word_overlap": overlap_baseline(items),
        "cost_usd": round(sum(o.cost_usd for o in outs), 4),
        "predictions": [
            {
                "item_id": i["item_id"],
                "kind": i["kind"],
                "gold_different": i["gold_different"],
                "explanation": i["explanation"],
                "references": i["references"],
                "verdict": o.verdict.value if o.verdict else None,
                "rationale": o.rationale,
                "error": o.error,
            }
            for i, o in zip(items, outs, strict=True)
        ],
    }
    tag = f"{prompt.split('/')[1]}_{model}" + (f"_{effort}" if effort else "") + ("_reviewed" if review else "") + (f"_pilot{limit}" if limit else "")
    result["path"] = str(save_result("explanation_grader", split, tag, result))
    return result
