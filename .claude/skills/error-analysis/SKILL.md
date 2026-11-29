---
name: error-analysis
description: Use when a tutor-coach metric is below target or worse than expected, when the user asks why a score is low or how to improve a component, or after any eval run that shows failures worth explaining.
---

# Error analysis (evaluation → back to modeling or data)

Purpose: turn a low number into an explanation and a tested fix. This is what lets you say *why* scores are not higher.

## Procedure

1. Load per-item predictions from the latest `evals/results/<component>/` file (dev split).
2. **Read failures, don't guess.** Take up to 30 failed items, read each in full (conversation, tutor answer, gold, prediction, rationale) and tag one cause per item:
   - `gold_ambiguous` — the expert label is debatable or another answer is equally valid
   - `taxonomy_overlap` — two classes are hard to separate even for humans
   - `context_missing` — the component didn't see information it needed
   - `prompt_instruction` — the prompt is unclear or contradicts itself
   - `format_failure` — output didn't parse or validate
   - `model_capability` — prompt is fine, model still wrong
   - `upstream_error` — an earlier component fed wrong input
   Add new tags if needed; keep the list short.
3. Count tags. The biggest bucket decides where the fix goes:
   - `gold_ambiguous`, `taxonomy_overlap` → data preparation (alternatives set, class merges) — this is a CRISP-DM back-loop, run `crisp-dm-phase-gate` to log it
   - `prompt_instruction`, `context_missing`, `format_failure` → modeling (new prompt version)
   - `model_capability` → try a stronger model or split the task
   - `upstream_error` → evaluate the upstream component first
4. **Change one thing**, bump the prompt version (never edit `vN` in place), rerun `component-eval` on dev, compare with confidence intervals.
5. Log to `docs/05_evaluation/03_error_analysis.md`:

```markdown
### <component> — <date>
- Metric: <name> <before> → <after> (n=…, CI …)
- Top causes: <tag: count, …>
- Example: <item id + one-line description>
- Change: <what and why> (prompt vN → vN+1)
- Remaining gap explanation: <why it is still not higher>
```

## Rules
- **One element per iteration** (AGENTS.md, iterative workflow): the smallest change that targets the biggest failure bucket — one definition, one rule, a few examples, a model or effort change. Re-run on the same dev items and compare with CIs; keep it only if it helps.
- **Stop when the target is met.** Don't add complexity "just in case"; an extra rule costs tokens and can break cases that worked.
- Add the step to the component's iteration table in `docs/05_evaluation/01_eval_summary.md`: version | change | score (CI) | kept?
- A fix that raises the score on dev but you can't explain is suspicious — check for leakage or overfitting to the dev items.
- Keep failed experiments in the log; they are evidence of the process.
