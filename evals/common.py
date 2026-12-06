"""Shared eval helpers: data loading, metrics with bootstrap CIs, result saving."""

from __future__ import annotations

import hashlib
import json
import random
from datetime import date
from pathlib import Path

from sklearn.metrics import accuracy_score, confusion_matrix, f1_score, precision_recall_fscore_support

ROOT = Path(__file__).resolve().parents[1]
PROCESSED = ROOT / "data" / "processed"
RESULTS = ROOT / "evals" / "results"
GOLD = ROOT / "evals" / "gold"
SEED = 20261129


def read_jsonl(path: Path) -> list[dict]:
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]


def write_jsonl(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in rows), encoding="utf-8")


def verify_test_hash() -> None:
    """Final test runs must call this first (component-eval skill)."""
    for line in (line for f in sorted(PROCESSED.glob("test*.sha256")) for line in f.read_text().splitlines()):
        digest, name = line.split()
        if hashlib.sha256((PROCESSED / name).read_bytes()).hexdigest() != digest:
            raise SystemExit(f"{name} does not match the frozen hash — refusing to evaluate on test")


def bootstrap_ci(values_fn, items: list, n: int = 2000, seed: int = SEED) -> tuple[float, float]:
    """95% percentile bootstrap CI of values_fn(sample) over resampled items."""
    rng = random.Random(seed)
    stats = sorted(values_fn([items[rng.randrange(len(items))] for _ in items]) for _ in range(n))
    return round(stats[int(0.025 * n)], 3), round(stats[int(0.975 * n) - 1], 3)


def classification_report(gold: list[str], pred: list[str], labels: list[str]) -> dict:
    p, r, f, s = precision_recall_fscore_support(gold, pred, labels=labels, zero_division=0)
    pairs = list(zip(gold, pred, strict=True))
    return {
        "n": len(gold),
        "accuracy": round(accuracy_score(gold, pred), 3),
        "accuracy_ci95": bootstrap_ci(lambda s: accuracy_score([g for g, _ in s], [q for _, q in s]), pairs),
        "macro_f1": round(f1_score(gold, pred, labels=labels, average="macro", zero_division=0), 3),
        "macro_f1_ci95": bootstrap_ci(lambda s: f1_score([g for g, _ in s], [q for _, q in s], labels=labels,
                                                          average="macro", zero_division=0), pairs),
        "per_class": {lab: {"precision": round(p[i], 3), "recall": round(r[i], 3), "f1": round(f[i], 3),
                            "support": int(s[i])} for i, lab in enumerate(labels)},
        "confusion": {"labels": labels + ["unclear", "error"],
                      "matrix": confusion_matrix(gold, pred, labels=labels + ["unclear", "error"]).tolist()},
    }


def save_result(component: str, split: str, tag: str, result: dict) -> Path:
    path = RESULTS / component / f"{date.today().isoformat()}_{split}_{tag}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    return path
