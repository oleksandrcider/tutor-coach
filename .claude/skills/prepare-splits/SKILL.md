---
name: prepare-splits
description: Use when cleaning data, building train/dev/test or few-shot/eval splits, creating gold sets, defining valid-alternative answers, or freezing the test set for tutor-coach (CRISP-DM data preparation).
---

# Prepare splits and gold sets (CRISP-DM phase 3)

Requires `docs/02_data_understanding/01_data_report.md` and a confirmed `data/taxonomy.yaml`. If missing, run `data-audit` first.

## Procedure

1. **Clean** with `scripts/prepare_data.py` (raw → `data/processed/`). Apply only the decisions recorded in the data report. Log each step's row count before/after.
2. **Group across datasets.** Give each problem a stable `group_id` (hash of the normalized problem text). All annotations of a StepVerify solution, and any MRBench conversation about the same problem, share that `group_id`.
3. **Split by `group_id`, never by row**, so the same problem can't appear in both few-shot examples and test:
   - `fewshot` — small pool used only inside prompts
   - `dev` — used freely while iterating on prompts
   - `test` — frozen; touched only by final `component-eval` runs
   Stratify by error position (early / middle / late step) where counts allow. Use a fixed seed; write it in `data/processed/SPLITS.md`.
4. **Freeze test.** Write the SHA-256 of each test file to `data/processed/test.sha256`. Evals must verify this hash before running.
5. **Accepted answers.** The success criterion "do not penalize valid alternatives" needs a gold definition, fixed in `docs/01_business_understanding/03_data_mining_goals.md` (D-6: only the step most teachers chose counts). Store per drill the accepted step, the teachers' descriptions (the reference for explanations) and the reference solution. Explanations and replies are judged on meaning and quality, so they need no list of alternatives; if a later decision widens the accepted steps, record how each was decided.
6. **Judge reference items.** Build them from dataset annotations, never by hand labelling (D-8): e.g. for the explanation grader, held-out teacher descriptions and other drills' descriptions; for the reply scorer, MRBench labels.
7. Update `docs/03_data_preparation/01_data_preparation.md`: each step, row counts, split sizes and error-position distribution per split, the accepted-answer policy.

## Rules
- Never edit files under `data/raw/`.
- Never look at test-set model outputs while iterating. If test was used for tuning, say so in the report.
- Every output must be reproducible: `python scripts/prepare_data.py` from raw gives identical hashes.
