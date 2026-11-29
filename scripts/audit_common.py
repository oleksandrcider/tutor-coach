"""Shared helpers for the phase-2 data audit scripts (read-only: never modifies data/raw)."""

from __future__ import annotations

import json
import re
import unicodedata
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
OUT = ROOT / "docs" / "02_data_understanding"
STATS = OUT / "stats"
FIGURES = OUT / "figures"

RARE_THRESHOLD = 0.03  # classes below 3% are flagged as rare


def load_json(path: Path):
    with path.open(encoding="utf-8") as f:
        return json.load(f)


def save_stats(name: str, stats: dict) -> Path:
    STATS.mkdir(parents=True, exist_ok=True)
    path = STATS / f"{name}.json"
    path.write_text(json.dumps(stats, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    return path


def normalize(text: str) -> str:
    """Lowercase, NFKC, drop punctuation, collapse whitespace — used for duplicate/overlap matching."""
    text = unicodedata.normalize("NFKC", text).lower()
    text = re.sub(r"[^\w\s]", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def word_count(text: str) -> int:
    """Whitespace word count — a rough token proxy (not model tokens)."""
    return len(text.split())


def distribution(values, rare_threshold: float = RARE_THRESHOLD) -> list[dict]:
    """Counts and shares per label, most common first, with a rare flag."""
    counts = Counter(values)
    total = sum(counts.values())
    return [
        {"label": label, "count": n, "pct": round(100 * n / total, 1), "rare": n / total < rare_threshold}
        for label, n in counts.most_common()
    ]


def describe(numbers: list[float]) -> dict:
    if not numbers:
        return {}
    s = sorted(numbers)
    q = lambda p: s[min(len(s) - 1, int(p * (len(s) - 1) + 0.5))]
    return {"n": len(s), "min": s[0], "p25": q(0.25), "median": q(0.5), "p75": q(0.75), "max": s[-1],
            "mean": round(sum(s) / len(s), 1)}


def jaccard(a: set, b: set) -> float:
    return len(a & b) / len(a | b) if a | b else 1.0


def print_dist(title: str, dist: list[dict], limit: int = 15) -> None:
    print(f"\n{title}")
    for row in dist[:limit]:
        flag = "  (rare)" if row["rare"] else ""
        print(f"  {row['count']:>5}  {row['pct']:>5.1f}%  {str(row['label'])[:80]}{flag}")
    if len(dist) > limit:
        rest = sum(r["count"] for r in dist[limit:])
        print(f"  ... {len(dist) - limit} more labels, {rest} rows")
