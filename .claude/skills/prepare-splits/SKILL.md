---
name: prepare-splits
description: Use when cleaning data, building train/dev/test or few-shot/eval splits, creating gold sets, defining valid-alternative answers, or freezing the test set for tutor-coach (CRISP-DM data preparation).
---

# Prepare splits and gold sets (CRISP-DM phase 3)

Requires `docs/02_data_understanding/01_data_report.md` and a confirmed `data/taxonomy.yaml`. If missing, run `data-audit` first.

## Procedure

1. **Clean** with `scripts/prepare_data.py` (raw → `data/processed/`). Apply only the decisions recorded in the data report. Log each step's row count before/after.
2. **Deduplicate across datasets.** Assign each conversation a stable `conv_id` (hash of normalized conversation history). A BRIDGE dialog that also appears in MRBench gets the same `conv_id`.
3. **Split by `conv_id`, never by row**, so the same conversation can't appear in both few-shot examples and test:
   - `fewshot` — small pool used only inside prompts
   - `dev` — used freely while iterating on prompts
   - `test` — frozen; touched only by final `component-eval` runs
   Stratify by error type (and strategy if counts allow). Use a fixed seed; write it in `data/processed/SPLITS.md`.
4. **Freeze test.** Write the SHA-256 of each test file to `data/processed/test.sha256`. Evals must verify this hash before running.
5. **Valid alternatives.** The success criterion "do not penalize valid alternatives" needs a gold definition. Build `data/processed/alternatives.jsonl`, one row per item, listing acceptable answers in addition to the expert's:
   - Strategy equivalence groups (e.g. "provide a hint" ≈ "ask a guiding question" for certain error types) — derive candidates from the error type × strategy cross-tab, confirm groups with the user
   - Replies from MRBench rated well on the key dimensions for the same dialog, even if they differ from the expert's strategy
   Record how each alternative was decided (`source: equivalence_group | mrbench_rating | manual`).
6. **Human-label sample for judges.** Draw ~30 dev items into `evals/human/` with empty label fields for the user to fill in. `judge-calibration` needs them.
7. Update `docs/03_data_preparation/01_data_preparation.md`: each step, row counts, split sizes and class distribution per split, alternatives policy.

## Rules
- Never edit files under `data/raw/`.
- Never look at test-set model outputs while iterating. If test was used for tuning, say so in the report.
- Every output must be reproducible: `python scripts/prepare_data.py` from raw gives identical hashes.
