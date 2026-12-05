"""Eval for profile_aggregator (DM-6) — stub until slice S2.

Planned (docs/01_business_understanding/03_data_mining_goals.md, DM-6): MRBench's 8 repliers act as tutors.
For each, seeded 20-reply assessments from data/processed/replies_dev.jsonl; the profile built from MRBench's human
labels is the reference, the profile built from the reply scorer's labels is the prediction. Metrics: top-1
agreement (>= 80%, 95% bootstrap CI), false-weakness rate (<= 20%), agreement vs number of replies. `margin`
(config `profile`) is tuned here on dev. Open S2 decisions: does "To some extent" count as a weakness; where reply
drills come from.

Until then the aggregator is checked by unit tests (tests/components/test_profile_aggregator.py): no tutor with a
known diagnosis profile exists (StepVerify has no annotator ids; simulated tutors were dropped), and the reply
scorer the check needs is built in S2.

    uv run python -m evals.run profile_aggregator      # explains the above and exits
"""

from __future__ import annotations


def run(**_) -> dict:
    raise SystemExit("profile_aggregator eval is planned for S2 (DM-6 on MRBench's repliers; needs the reply scorer). "
                     "S1 checks: uv run pytest tests/components/test_profile_aggregator.py")
