"""Blind review of MRBench's reply labels, so debatable ones can be set aside (D-17, S2).

A stronger model than the reply scorer reads each reply with its dialogue, the reference solution where one
exists, and MRBench's four labels, and says per dimension whether the label is *clear* under the shared-task
definitions or *debatable* (another label at least as defensible). It never sees the reply scorer's output, so
the review can't favour the scorer. No hand labels (D-8); verdicts are reported with counts next to the raw
numbers. Risk, stated with every result: the reviewer and the scorer are both Claude models.

    uv run python scripts/review_reply_labels.py --split dev --subset iter --limit 10   # pilot
    uv run python scripts/review_reply_labels.py --split dev --subset iter              # 320-reply iteration subset
    uv run python scripts/review_reply_labels.py --split dev --subset assess            # DM-6 assessment replies (800)
    uv run python scripts/review_reply_labels.py --split test                           # also writes the test hash

Output: data/processed/reply_label_review_<split>[_<subset>].jsonl, one row per reply (pilots: *_pilot.jsonl).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import random
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from pydantic import create_model

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from evals.profile_aggregator import assessment_reply_ids
from evals.reply_scorer import iter_dialogues, replies
from tutor_coach.llm import CONFIG, LLMError, load_prompt, model_for, structured_call
from tutor_coach.taxonomy import REPLY_DIMENSIONS, TAXONOMY, LabelReview

PROCESSED = ROOT / "data" / "processed"
SEED = 20261129
ROLE = "reply_label_reviewer"
LABELS: list[str] = TAXONOMY["reply_label_review"]
Review = create_model("Review", rationale=(str, ...), **{d: (LabelReview, ...) for d in REPLY_DIMENSIONS})


def message(item: dict) -> str:
    text = f"<dialogue>\n{item['dialogue']}\n</dialogue>"
    if item.get("reference_solution"):
        text += f"\n\n<reference_solution>\n{item['reference_solution']}\n</reference_solution>"
    labels = "\n".join(f"{d}: {item['gold'][d]}" for d in REPLY_DIMENSIONS)
    return f"{text}\n\n<reply>\n{item['reply']}\n</reply>\n\n<annotator_labels>\n{labels}\n</annotator_labels>"


def review(item: dict, model: str, prompt_version: str) -> dict:
    system = load_prompt(prompt_version).replace("{labels}", ", ".join(LABELS))
    out = {"item_id": item["item_id"], "gold": item["gold"], "model": model, "prompt_version": prompt_version}
    try:
        res = structured_call(model=model, prompt_version=prompt_version, system=system, user=message(item),
                              output_model=Review, effort="medium", max_tokens=4000)
    except LLMError as e:
        return out | {"verdicts": None, "rationale": "", "error": str(e), "cost_usd": 0.0}
    return out | {"verdicts": {d: getattr(res.output, d).value for d in REPLY_DIMENSIONS},
                  "rationale": res.output.rationale, "error": None, "served_model": res.model,
                  "cost_usd": res.cost_usd}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", default="dev", choices=["dev", "test"])
    ap.add_argument("--subset", default=None, choices=["iter", "assess"])
    ap.add_argument("--limit", type=int, default=None)
    args = ap.parse_args()
    model, prompt_version = model_for(ROLE), CONFIG["prompts"][ROLE]
    items = replies(args.split)
    if args.subset == "iter":
        keep = iter_dialogues(args.split)
        items = [i for i in items if i["dialogue_id"] in keep]
    elif args.subset == "assess":
        keep = assessment_reply_ids(args.split)
        items = [i for i in items if i["item_id"] in keep]
    if args.limit:
        items = random.Random(SEED).sample(items, args.limit)
    with ThreadPoolExecutor(max_workers=6) as pool:
        out = list(pool.map(lambda i: review(i, model, prompt_version), items))
    out.sort(key=lambda r: r["item_id"])
    name = (f"reply_label_review_{args.split}" + (f"_{args.subset}" if args.subset else "")
            + ("_pilot" if args.limit else "") + ".jsonl")
    text = "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in out)
    (PROCESSED / name).write_text(text, encoding="utf-8")
    if args.split == "test" and not args.limit and not args.subset:
        (PROCESSED / "test_reply_label_review.sha256").write_text(
            f"{hashlib.sha256(text.encode()).hexdigest()}  {name}\n")
    ok = [r for r in out if r["verdicts"]]
    print(json.dumps({"file": name, "n": len(out), "errors": len(out) - len(ok),
                      "debatable": {d: sum(r["verdicts"][d] == "debatable" for r in ok) for d in REPLY_DIMENSIONS},
                      "debatable_by_gold": {d: dict(Counter(r["gold"][d] for r in ok if r["verdicts"][d] == "debatable"))
                                            for d in REPLY_DIMENSIONS},
                      "cost_usd": round(sum(r["cost_usd"] for r in out), 4)}, default=str))


if __name__ == "__main__":
    main()
