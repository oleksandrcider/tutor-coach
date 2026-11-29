"""Validate simulated tutor answers (simulate-tutors skill): gold achievability, artefacts, keyword baseline.

Run: uv run python scripts/validate_simulation.py [run_id]
"""

from __future__ import annotations

import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path
from statistics import mean

import yaml

ROOT = Path(__file__).resolve().parents[1]
TAXONOMY = yaml.safe_load((ROOT / "data" / "taxonomy.yaml").read_text(encoding="utf-8"))
GRADED = TAXONOMY["error_type"]["graded"]
K = 3  # D-4: weakness reported only after >= 3 occurrences

LABEL_WORDS = re.compile(r"\b(guess\w*|careless\w*|misinterpret\w*|misread\w*|misunderst\w*|right idea|"
                         r"right track|on track)\b", re.IGNORECASE)
# Naive keyword classifier — the floor any real parser must clearly beat.
KEYWORDS = {
    "guess": r"guess|random|no idea|doesn'?t understand|don'?t understand|not understand|clicked|confus|"
             r"no method|without (a )?method|shot in the dark|picked",
    "misinterpret": r"misread|read the (question|problem)|different question|what (the question|it) (was )?ask|"
                    r"thought the question|mixed up what|understood the question|asked for",
    "careless": r"careless|slip|typo|rush|too fast|quick|attention|copied|by accident|mistyp|mental math",
    "right-idea": r"right track|on track|right path|partway|almost|close|mostly|missing (one|a) (piece|step|part)|"
                  r"didn'?t finish|not finish|nudge|incomplete",
}


def keyword_predict(text: str) -> str | None:
    scores = {k: len(re.findall(p, text, re.IGNORECASE)) for k, p in KEYWORDS.items()}
    best = max(scores.values())
    return None if best == 0 else max(scores, key=lambda k: (scores[k], -GRADED.index(k)))


def oracle_profile(rows: list[dict]) -> str:
    """Perfect parser + simple aggregator: true type with most misdiagnoses (>= K), else none."""
    wrong = Counter(r["true_type"] for r in rows if r["believed_type"] not in r["acceptable_error_types"])
    if not wrong:
        return "none"
    top, n = wrong.most_common(1)[0]
    ties = [t for t, c in wrong.items() if c == n]
    return f"misdiagnoses:{top}" if n >= K and len(ties) == 1 else "none"


def main() -> None:
    run_id = sys.argv[1] if len(sys.argv) > 1 else "s1_dev_v2"
    rows = [json.loads(x) for x in (ROOT / "data" / "simulated" / "answers" / f"{run_id}.jsonl").read_text().splitlines()]
    personas = {p["persona_id"]: p for p in yaml.safe_load(
        (ROOT / "data" / "simulated" / "personas.yaml").read_text(encoding="utf-8"))["personas"]}
    out: dict = {"run_id": run_id, "answers": len(rows)}

    # 1. Gold achievability: does the planned weakness show up in the generated plan?
    by_p = defaultdict(list)
    for r in rows:
        by_p[r["persona_id"]].append(r)
    per_persona = {}
    for pid, rs in sorted(by_p.items()):
        wrong = Counter(r["true_type"] for r in rs if r["believed_type"] not in r["acceptable_error_types"])
        per_persona[pid] = {"gold": personas[pid]["gold_top_weakness"], "oracle": oracle_profile(rs),
                            "misdiagnoses_by_true_type": dict(wrong), "total_wrong": sum(wrong.values())}
    out["per_persona"] = per_persona
    out["oracle_top1_accuracy"] = round(mean(v["gold"] == v["oracle"] for v in per_persona.values()), 3)

    # 2. Label words in "why"
    leaks = [r for r in rows if LABEL_WORDS.search(r["answers"]["why"])]
    out["why_contains_label_words"] = {"count": len(leaks), "pct": round(100 * len(leaks) / len(rows), 1),
                                       "by_believed_type": dict(Counter(r["believed_type"] for r in leaks)),
                                       "words": dict(Counter(m.lower() for r in leaks
                                                             for m in LABEL_WORDS.findall(r["answers"]["why"])))}

    # 3. Keyword baseline on the "why" answer vs the believed type
    preds = [(r["believed_type"], keyword_predict(r["answers"]["why"])) for r in rows]
    out["keyword_baseline"] = {
        "accuracy": round(mean(p == g for g, p in preds), 3),
        "no_keyword_hit": sum(p is None for _, p in preds),
        "per_type_recall": {t: round(mean(p == g for g, p in preds if g == t), 3) for t in GRADED},
        "majority_class_accuracy": round(Counter(g for g, _ in preds).most_common(1)[0][1] / len(preds), 3),
    }

    # 4. Length artefacts
    out["why_words_by_believed_type"] = {t: round(mean(len(r["answers"]["why"].split()) for r in rows
                                                       if r["believed_type"] == t), 1) for t in GRADED}
    out["why_words_injected_vs_clean"] = {
        "injected": round(mean(len(r["answers"]["why"].split()) for r in rows if r["injected"]), 1),
        "clean": round(mean(len(r["answers"]["why"].split()) for r in rows if not r["injected"]), 1)}

    path = ROOT / "data" / "simulated" / "answers" / f"{run_id}.validation.json"
    path.write_text(json.dumps(out, indent=2), encoding="utf-8")
    for pid, v in per_persona.items():
        flag = "" if v["gold"] == v["oracle"] else "   <-- planned weakness not dominant"
        print(f"{pid} gold={v['gold']:<26} oracle={v['oracle']:<26} wrong={v['misdiagnoses_by_true_type']}{flag}")
    for k in ["oracle_top1_accuracy", "why_contains_label_words", "keyword_baseline",
              "why_words_by_believed_type", "why_words_injected_vs_clean"]:
        print(f"{k}: {out[k]}")
    print(f"-> {path.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
