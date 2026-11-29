---
name: component-eval
description: Use when creating, running, or updating the evaluation of any tutor-coach component or the end-to-end system, when choosing metrics, building gold sets, or when the user asks for scores, metrics, or eval results.
---

# Component evaluation (CRISP-DM phase 5)

Every component in `src/tutor_coach/registry.yaml` must have a current results file. Scores without an explanation don't count — always say why a score is what it is.

## Procedure

1. Read the component's contract and registry entry.
2. **Pick metrics** from `references/metrics.md` for that component. Write one line justifying each. Include a **baseline** (majority class, random, keyword rule, or "copy the expert's strategy") — a score means nothing without one.
3. **Gold set** `evals/gold/<name>.jsonl`: ≥30 items from `dev` while iterating; the final run uses `test` (verify `data/processed/test.sha256` first). Include edge cases: rare classes, valid alternatives, competent tutors, ambiguous items.
4. **Run** `python -m evals.run <name> --split dev|test`. Re-use the LLM cache keyed by (model id, prompt version, input hash); fixed seeds for any sampling in code. Never send `temperature` — current Claude models reject it. Prefer the Batch API for full runs (50% cheaper).
5. **Save** `evals/results/<name>/<YYYY-MM-DD>_<split>_<prompt_version>.json` with: metrics, baseline metrics, n, model ids, prompt version, per-item predictions.
6. **Report** — add or update the component's row in `docs/05_evaluation/01_eval_summary.md`:

| Component | Metric | Score | Baseline | Target | n | Split | Verdict |
|---|---|---|---|---|---|---|---|

   and below the table, for this component: confusion matrix or score distribution, 3 failure examples, and a one-paragraph "why not higher".
7. Any metric below target → hand over to `error-analysis`.

## Rules
- For small n, report a 95% bootstrap confidence interval; don't claim one prompt beats another when intervals overlap.
- Report per-class metrics, not just the average — the long-tail classes are where the system fails.
- If an LLM judge produces the score, the judge must have a `judge-calibration` result; otherwise mark the score "uncalibrated".
- Never tune on `test`. If you looked at test failures, the next test number is no longer clean — note it.
