"""Eval runner: uv run python -m evals.run <component> [--split dev] [--model M] [--limit N]."""

from __future__ import annotations

import argparse
import importlib
import json

COMPONENTS: list[str] = ["drill_selector", "step_grader", "explanation_grader", "feedback_generator", "profile_aggregator"]   # evals/<component>.py modules; filled as components are added


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("component", choices=COMPONENTS or None)
    ap.add_argument("--split", default="dev", choices=["dev", "test"])
    ap.add_argument("--model", default=None)
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--prompt", default=None, help="prompt version, e.g. explanation_grader/v2")
    args = ap.parse_args()
    if not COMPONENTS:
        raise SystemExit("no components yet")
    if args.split == "test":
        from evals.common import verify_test_hash
        verify_test_hash()
    result = importlib.import_module(f"evals.{args.component}").run(
        split=args.split, model=args.model, limit=args.limit, workers=args.workers, prompt=args.prompt)
    print(json.dumps({k: v for k, v in result.items() if k != "predictions"}, indent=2))


if __name__ == "__main__":
    main()
