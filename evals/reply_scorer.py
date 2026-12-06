"""Eval for reply_scorer (DM-4). Gold: MRBench's human label per reply and dimension (one annotator, Q6).

Items: every reply in data/processed/replies_<split>.jsonl (dev: 106 dialogues x 8 replies = 848), scored with the
dialogue as context, as the annotators saw it.

Metrics per dimension (03_data_mining_goals.md, D-16):
- target: F1 of "No" ("No" vs the other two labels) >= 0.7, with precision, recall and a 95% bootstrap CI
- reported: quadratic-weighted kappa, accuracy, macro-F1 over the three labels, confusion matrix
Baseline: the majority label per dimension on the same items (macro-F1; its F1 of "No" is 0, kappa 0).

Iteration subset (`--subset iter`, decided 2026-12-06): 40 dev dialogues x 8 replies = 320, drawn with a fixed
seed from the dialogues that are not *close* to a drill, so the D-10 check stays untouched by tuning. Prompt
versions are compared on it with a paired bootstrap of the F1 difference (`compare`); the kept version is then
confirmed on all dev replies, which DM-6 needs anyway.

Reporting (D-17): binary only ("No" vs the rest), on the labels the blind review judged *clear*
(`scripts/review_reply_labels.py`, `data/processed/reply_label_review_<split>[_<subset>].jsonl`); the raw number
goes next to it. `python -m evals.reply_scorer <result.json> ...` re-scores saved results on the clean set.

Run-to-run noise (measured 2026-12-06): identical runs differ by up to 0.05 in F1 of "No", so versions are compared
on the mean of 2 runs; `--repeat 1` draws an independent second sample (separate cache entries).

    uv run python -m evals.run reply_scorer --limit 10           # pilot: seeded sample of replies
    uv run python -m evals.run reply_scorer --subset iter        # iteration subset (320 replies)
    uv run python -m evals.run reply_scorer --subset iter --repeat 1   # second, independent run
    uv run python -m evals.run reply_scorer                      # all dev replies
"""

from __future__ import annotations

import json
import random
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from sklearn.metrics import cohen_kappa_score, f1_score, precision_recall_fscore_support

from evals.common import GOLD, PROCESSED, SEED, bootstrap_ci, classification_report, read_jsonl, save_result
from tutor_coach.components import reply_scorer as rs
from tutor_coach.llm import CONFIG, model_for
from tutor_coach.taxonomy import REPLY_DIMENSIONS

LABELS = rs.LABELS
NO = LABELS[-1]   # "No": the only rating that becomes a weakness (D-11)
assert NO == "No"


def replies(split: str) -> list[dict]:
    refs = {r["item_id"]: r["reference_solution"] for r in read_jsonl(PROCESSED / f"reply_refs_{split}.jsonl")}
    return [{"item_id": f"{it['item_id']}#{r['tutor']}", "dialogue_id": it["item_id"], "tutor": r["tutor"],
             "dialogue": it["history"], "reply": r["response"], "gold": r["labels"],
             "reference_solution": refs.get(it["item_id"])}
            for it in read_jsonl(PROCESSED / f"replies_{split}.jsonl") for r in it["responses"]]


ITER_DIALOGUES = 40


def iter_dialogues(split: str = "dev") -> set[str]:
    """Fixed iteration subset: ITER_DIALOGUES dialogues, none of them close to a drill (D-10 check)."""
    close = {r["item_id"] for r in read_jsonl(GOLD / "reply_drill_overlap_dev.jsonl") if r["dialogue_state"] == "close"}
    ids = sorted({it["item_id"] for it in read_jsonl(PROCESSED / f"replies_{split}.jsonl")} - close)
    random.Random(f"{SEED}:reply_iter").shuffle(ids)
    return set(ids[:ITER_DIALOGUES])


def compare(base: dict, new: dict, n: int = 2000) -> dict:
    """Paired bootstrap of F1-of-No differences (new - base) on the replies both results share."""
    a = {p["item_id"]: p for p in base["predictions"] if p["pred"]}
    b = {p["item_id"]: p for p in new["predictions"] if p["pred"]}
    ids = sorted(a.keys() & b.keys())
    out = {}
    for d in REPLY_DIMENSIONS:
        rows = [(a[i]["gold"][d], a[i]["pred"][d], b[i]["pred"][d]) for i in ids]
        diff = lambda rs_: f1_no([(g, q) for g, _, q in rs_]) - f1_no([(g, q) for g, q, _ in rs_])
        lo, hi = bootstrap_ci(diff, rows, n=n)
        out[d] = {"diff": round(diff(rows), 3), "ci95": (lo, hi), "helps": lo > 0, "hurts": hi < 0}
    return {"n": len(ids), "dimensions": out}


def f1_no(pairs: list[tuple[str, str]]) -> float:
    return f1_score([g == NO for g, _ in pairs], [p == NO for _, p in pairs], zero_division=0)


def dimension_metrics(gold: list[str], pred: list[str]) -> dict:
    pairs = list(zip(gold, pred, strict=True))
    p, r, f, _ = precision_recall_fscore_support([g == NO for g in gold], [q == NO for q in pred],
                                                 average="binary", zero_division=0)
    ok = [(g, q) for g, q in pairs if q in LABELS]
    rep = classification_report(gold, pred, LABELS)
    return {
        "f1_no": round(f, 3), "f1_no_ci95": bootstrap_ci(f1_no, pairs),
        "precision_no": round(p, 3), "recall_no": round(r, 3),
        "support_no": sum(g == NO for g in gold), "predicted_no": sum(q == NO for q in pred),
        "weighted_kappa": round(cohen_kappa_score([g for g, _ in ok], [q for _, q in ok], labels=LABELS,
                                                  weights="quadratic"), 3),
        "accuracy": rep["accuracy"], "macro_f1": rep["macro_f1"], "macro_f1_ci95": rep["macro_f1_ci95"],
        "per_class": rep["per_class"], "confusion": rep["confusion"],
    }


def binary(pairs: list[tuple[str, str]]) -> dict:
    """F1, precision and recall of "No" vs the rest (D-17), with a bootstrap CI on F1."""
    tp = sum(g == NO and q == NO for g, q in pairs)
    fp = sum(g != NO and q == NO for g, q in pairs)
    fn = sum(g == NO and q != NO for g, q in pairs)
    return {"n": len(pairs), "support_no": tp + fn, "predicted_no": tp + fp, "tp": tp, "fp": fp, "fn": fn,
            "precision_no": round(tp / (tp + fp), 3) if tp + fp else 0.0,
            "recall_no": round(tp / (tp + fn), 3) if tp + fn else 0.0,
            "f1_no": round(f1_no(pairs), 3), "f1_no_ci95": bootstrap_ci(f1_no, pairs)}


def review_path(split: str, subset: str | None) -> Path:
    return PROCESSED / f"reply_label_review_{split}{'_' + subset if subset else ''}.jsonl"


def load_review(split: str, subset: str | None) -> dict[str, dict] | None:
    """item_id -> {dimension: clear | debatable}; None if the review hasn't been run for this item set."""
    path = review_path(split, subset)
    if not path.exists():
        return None
    return {r["item_id"]: r["verdicts"] for r in read_jsonl(path) if r["verdicts"]}


def clean_report(predictions: list[dict], review: dict[str, dict]) -> dict:
    """Binary metrics per dimension on the labels judged clear, next to the raw ones (D-17)."""
    out = {}
    for d in REPLY_DIMENSIONS:
        rows = [p for p in predictions if p["pred"] and p["item_id"] in review]
        clean = [(p["gold"][d], p["pred"][d]) for p in rows if review[p["item_id"]][d] == "clear"]
        raw = [(p["gold"][d], p["pred"][d]) for p in rows]
        out[d] = {"clean": binary(clean), "raw": binary(raw), "set_aside": len(raw) - len(clean)}
    return out


def baseline(gold: list[str]) -> dict:
    major = Counter(gold).most_common(1)[0][0]
    pred = [major] * len(gold)
    return {"label": major, "accuracy": round(sum(g == major for g in gold) / len(gold), 3),
            "macro_f1": round(f1_score(gold, pred, labels=LABELS, average="macro", zero_division=0), 3),
            "f1_no": round(f1_no(list(zip(gold, pred, strict=True))), 3), "weighted_kappa": 0.0}


def run(split: str = "dev", model: str | None = None, limit: int | None = None, workers: int = 8,
        prompt: str | None = None, effort: str | None = None, subset: str | None = None, repeat: int = 0,
        **_) -> dict:
    model = model or model_for("reply_scorer")
    prompt = prompt or CONFIG["prompts"]["reply_scorer"]
    effort = effort or CONFIG.get("effort", {}).get("reply_scorer", "low")
    items = replies(split)
    if subset == "iter":
        keep = iter_dialogues(split)
        items = [i for i in items if i["dialogue_id"] in keep]
    elif subset:
        raise ValueError(f"unknown subset {subset}")
    if limit:
        items = random.Random(SEED).sample(items, limit)

    def score(i: dict) -> rs.Output:
        return rs.run(rs.Input(item_id=i["item_id"], dialogue=i["dialogue"], reply=i["reply"],
                               reference_solution=i["reference_solution"]), model=model,
                      prompt_version=prompt, effort=effort, repeat=repeat)

    with ThreadPoolExecutor(max_workers=workers) as pool:
        outs = list(pool.map(score, items))
    pred = {d: [o.labels[d].value if o.labels else "error" for o in outs] for d in REPLY_DIMENSIONS}
    gold = {d: [i["gold"][d] for i in items] for d in REPLY_DIMENSIONS}
    dims = {d: dimension_metrics(gold[d], pred[d]) | {"baseline_majority": baseline(gold[d])} for d in REPLY_DIMENSIONS}
    result = {
        "component": "reply_scorer", "split": split, "subset": subset, "model": model, "prompt_version": prompt,
        "effort": effort, "repeat": repeat,
        "n": len(items), "errors": sum(o.labels is None for o in outs),
        "target": "F1 of No >= 0.7 on each dimension (D-16)",
        "summary": {d: {k: dims[d][k] for k in ("f1_no", "f1_no_ci95", "precision_no", "recall_no",
                                                "weighted_kappa", "macro_f1")} for d in REPLY_DIMENSIONS},
        "dimensions": dims,
        "cost_usd": round(sum(o.cost_usd for o in outs), 4),
        "predictions": [{"item_id": i["item_id"], "tutor": i["tutor"], "reply": i["reply"], "gold": i["gold"],
                         "has_reference": bool(i["reference_solution"]),
                         "pred": {d: v.value for d, v in o.labels.items()} if o.labels else None,
                         "rationale": o.rationale, "error": o.error} for i, o in zip(items, outs, strict=True)],
    }
    tag = f"{prompt.split('/')[1]}_{model}" + (f"_{effort}" if effort != "low" else "") + (
        f"_{subset}" if subset else "") + (f"_r{repeat}" if repeat else "") + (
        f"_pilot{limit}" if limit else "")
    review = load_review(split, subset) if not limit else None
    result["clean"] = clean_report(result["predictions"], review) if review else None
    result["path"] = str(save_result("reply_scorer", split, tag, result))
    return result


def rescore(path: str) -> dict:
    """Re-score a saved result file on the clean set of its split and subset."""
    res = json.loads(Path(path).read_text(encoding="utf-8"))
    review = load_review(res["split"], res.get("subset"))
    if review is None:
        raise SystemExit(f"no label review at {review_path(res['split'], res.get('subset'))}")
    return clean_report(res["predictions"], review)


if __name__ == "__main__":
    import sys

    for f in sys.argv[1:]:
        rep = rescore(f)
        print(Path(f).name)
        for d, m in rep.items():
            c, r = m["clean"], m["raw"]
            print(f"  {d:24} clean F1 {c['f1_no']:.3f} {c['f1_no_ci95']} P {c['precision_no']:.3f} "
                  f"R {c['recall_no']:.3f} (n {c['n']}, set aside {m['set_aside']}) | raw F1 {r['f1_no']:.3f}")
