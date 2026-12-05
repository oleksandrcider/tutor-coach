---
name: data-audit
description: Use when loading, exploring, or profiling the StepVerify or MRBench datasets (or any new dataset) for tutor-coach, when the user asks about label distributions, data quality, dataset overlap, or when producing the CRISP-DM data understanding report.
---

# Data audit (CRISP-DM phase 2)

Goal: know the data well enough to decide splits, taxonomy, and which components are feasible — before writing any model code.

## Procedure

1. **Locate and record the source.** For each dataset write to `data/raw/<dataset>/SOURCE.md`: URL, version/commit, license, citation, download date. Raw files are read-only after download.
2. **Read the real schema.** Load the data and print the actual field names and 3 full examples. Never assume field names from memory or from papers — use what the files contain.
3. **Write `scripts/audit_<dataset>.py`** that is re-runnable and prints/saves:
   - row count, unique conversations, nulls per field, exact and near-duplicate conversations
   - conversation length (turns, tokens) distribution
   - label distribution for every annotation field (StepVerify: first wrong step, error category, description coverage; MRBench: each quality dimension) — counts and %, flag classes < 3% as rare
   - annotator agreement wherever an item has several annotations (StepVerify: same step, same category; Cohen's κ) — decides which labels can serve as a grading key
   - for MRBench: how many responses per dialog and from which tutors; label agreement if multiple annotators
4. **Measure overlap.** Some StepVerify problems also appear inside MRBench conversations, and one StepVerify solution can carry several annotations. Match by normalized problem text and report how many overlap. This drives the split strategy in `prepare-splits`.
5. **Write the report** to `docs/02_data_understanding/01_data_report.md`:
   - Sources table, schema table, distributions (tables, plus charts saved to `docs/02_data_understanding/figures/`)
   - Data quality issues, each with: what, how many rows, decision (drop / keep / merge class / relabel)
   - Implications for the system, e.g. "two error types are rarely distinguished by annotators → consider merging them"
6. **Propose `data/taxonomy.yaml`** from the observed labels (exact strings as in the data, plus any merges you recommend and why). Ask the user to confirm merges before writing it.

## Rules
- Report numbers, not impressions. Every claim in the report needs a count.
- Do not clean or modify data here — only observe and recommend. Cleaning happens in `prepare-splits`.
- Never send dataset contents to an external service other than the configured LLM provider.
