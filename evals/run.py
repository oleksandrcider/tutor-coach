"""Eval runner: uv run python -m evals.run <component> [--split dev] [--model M] [--limit N]."""

from __future__ import annotations

import argparse
import importlib
import json

COMPONENTS: list[str] = ["drill_selector", "step_grader", "explanation_grader", "feedback_generator", "profile_aggregator", "reply_scorer"]   # evals/<component>.py modules; filled as components are added


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("component", choices=COMPONENTS or None)
    ap.add_argument("--split", default="dev", choices=["dev", "test"])
    ap.add_argument("--model", default=None)
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--prompt", default=None, help="prompt version, e.g. explanation_grader/v2")
    ap.add_argument("--effort", default=None, choices=["low", "medium", "high"], help="explanation_grader, reply_scorer")
    ap.add_argument("--subset", default=None, choices=["iter"], help="reply_scorer: fixed 320-reply iteration subset")
    ap.add_argument("--repeat", type=int, default=0, help="reply_scorer: independent re-run (new cache entries)")
    ap.add_argument("--reviewed", action="store_true", help="explanation_grader: drop invalid teacher notes (D-14)")
    args = ap.parse_args()
    if not COMPONENTS:
        raise SystemExit("no components yet")
    if args.split == "test":
        from evals.common import verify_test_hash
        verify_test_hash()
    result = importlib.import_module(f"evals.{args.component}").run(
        split=args.split, model=args.model, limit=args.limit, workers=args.workers, prompt=args.prompt,
        **({"review": True} if args.reviewed else {}), **({"effort": args.effort} if args.effort else {}),
        **({"subset": args.subset} if args.subset else {}), **({"repeat": args.repeat} if args.repeat else {}))
    print(json.dumps({k: v for k, v in result.items() if k != "predictions"}, indent=2))


if __name__ == "__main__":
    main()
