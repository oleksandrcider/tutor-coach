"""Eval: reasoning parser (DM-2).

Gold: the error type each simulated tutor was made to believe (data/simulated/answers/s1_dev_v3.jsonl);
later also the human sample (evals/human/s1_tutor_answers.jsonl) once filled in.

Metrics (why):
- macro-F1 + per-class P/R/F1 + confusion: classes are imbalanced; accuracy hides rare-class failures.
- accuracy on injected answers (tutor believes a WRONG cause): the parser must report the tutor's belief, not
  correct it — "corrected to the true label" is the failure that would hide weaknesses from the profile.
- baselines: keyword rule (tutor_coach.baselines) and majority class.
"""

from __future__ import annotations

import random
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

from evals.common import GOLD, PROCESSED, ROOT, classification_report, read_jsonl, save_result, write_jsonl
from tutor_coach.baselines import keyword_predict
from tutor_coach.components import reasoning_parser
from tutor_coach.llm import model_for
from tutor_coach.taxonomy import GRADED_ERRORS

SIM_RUN = ROOT / "data" / "simulated" / "answers" / "s1_dev_v3.jsonl"
GOLD_FILE = GOLD / "reasoning_parser.jsonl"


def build_gold() -> list[dict]:
    drills = {r["conv_id"]: r for r in read_jsonl(PROCESSED / "bridge_dev.jsonl")}
    rows = [{"answer_id": f"{r['persona_id']}:{r['conv_id']}", "source": "simulated:s1_dev_v3",
             "conv_id": r["conv_id"], "lesson_topic": drills[r["conv_id"]]["lesson_topic"],
             "history": drills[r["conv_id"]]["history"], "mistake": r["answers"]["mistake"], "why": r["answers"]["why"],
             "gold": r["believed_type"], "true_type": r["true_type"], "injected": r["injected"]}
            for r in read_jsonl(SIM_RUN)]
    write_jsonl(GOLD_FILE, rows)
    return rows


def stratified_sample(rows: list[dict], per_label: int) -> list[dict]:
    """per_label items per gold label, injected answers first (they are the hard, important cases)."""
    rng = random.Random(20261129)
    out = []
    for lab in GRADED_ERRORS:
        inj = [r for r in rows if r["gold"] == lab and r["injected"]]
        clean = [r for r in rows if r["gold"] == lab and not r["injected"]]
        rng.shuffle(inj)
        rng.shuffle(clean)
        k = min(len(inj), per_label // 2)
        out += inj[:k] + clean[: per_label - k]
    return out


def predict(rows: list[dict], model: str, workers: int, prompt_version: str) -> list[dict]:
    def one(r):
        out = reasoning_parser.run(reasoning_parser.Input(answer_id=r["answer_id"], lesson_topic=r["lesson_topic"],
                                                          history=r["history"], mistake=r["mistake"], why=r["why"]),
                                   model=model, prompt_version=prompt_version)
        return {**r, "pred": out.error_type or "error", "rationale": out.rationale, "served_model": out.model,
                "error": out.error, "cost_usd": out.cost_usd, "input_tokens": out.input_tokens,
                "output_tokens": out.output_tokens}
    with ThreadPoolExecutor(max_workers=workers) as pool:
        return list(pool.map(one, rows))


def run(split: str = "dev", model: str | None = None, limit: int | None = None, workers: int = 6,
        prompt: str | None = None, **_) -> dict:
    assert split == "dev", "simulated answers exist for dev only; test population comes later"
    model = model or model_for("reasoning_parser")
    prompt_version = prompt or reasoning_parser.PROMPT_VERSION
    rows = build_gold()
    tag_n = "all"
    if limit:
        rows, tag_n = stratified_sample(rows, limit // len(GRADED_ERRORS)), f"n{limit}"
    preds = predict(rows, model, workers, prompt_version)
    gold = [p["gold"] for p in preds]
    pred = [p["pred"] for p in preds]
    labels = list(GRADED_ERRORS)
    inj = [p for p in preds if p["injected"]]
    kw = [keyword_predict(r["why"]) or "unclear" for r in rows]
    result = {
        "component": "reasoning_parser", "split": split, "gold_source": "simulated:s1_dev_v3", "model": model,
        "served_models": dict(Counter(p["served_model"] for p in preds)),
        "prompt_version": prompt_version, "n": len(preds),
        "metrics": classification_report(gold, pred, labels),
        "injected": {
            "n": len(inj),
            "accuracy": round(sum(p["pred"] == p["gold"] for p in inj) / len(inj), 3) if inj else None,
            "corrected_to_true_type": sum(p["pred"] == p["true_type"] for p in inj),
        },
        "clean_accuracy": round(sum(p["pred"] == p["gold"] for p in preds if not p["injected"])
                                / max(1, sum(not p["injected"] for p in preds)), 3),
        "unclear": pred.count("unclear"), "errors": pred.count("error"),
        "baselines": {
            "keyword": classification_report(gold, kw, labels)["accuracy"],
            "keyword_macro_f1": classification_report(gold, kw, labels)["macro_f1"],
            "majority_class": round(Counter(gold).most_common(1)[0][1] / len(gold), 3),
        },
        "target": "error-type macro-F1 >= 0.70 (DM-2); clearly above keyword baseline",
        "cost_usd_new_calls": round(sum(p["cost_usd"] for p in preds), 4),
        "tokens": {"input": sum(p["input_tokens"] for p in preds), "output": sum(p["output_tokens"] for p in preds)},
        "predictions": [{k: p[k] for k in ("answer_id", "gold", "pred", "true_type", "injected", "rationale", "why")}
                        for p in preds],
    }
    tag = f"{prompt_version.split('/')[1]}_{model}_{tag_n}"
    result["path"] = str(save_result("reasoning_parser", split, tag, result))
    return result
