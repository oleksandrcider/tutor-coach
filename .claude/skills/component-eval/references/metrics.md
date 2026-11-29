# Metric menu for tutor-coach

Pick per component; adjust if the component design changes.

## Drill selector (deterministic)
- **Coverage**: share of taxonomy labels (error types × key strategies) represented in a drill set
- **Balance**: KL divergence or max/min ratio of label counts vs the target distribution
- Why: a drill set that never shows `careless` errors can't detect a tutor who misses them

## Response intake / completeness check
- **Completeness rate**: % of submissions with every required field (reply, diagnosis, strategy reasoning)
- **Follow-up precision / recall**: when the system asks the tutor to elaborate, was the answer actually incomplete? (gold: hand-labelled sample)
- **Turns to complete**: average number of follow-ups

## Reasoning parser (free text → error type / strategy; intention extracted for feedback only)
- **Macro-F1 and per-class P/R/F1** for error type and strategy; confusion matrix. Intention is not scored (decision D-2 in `docs/01_business_understanding/03_data_mining_goals.md`)
- **Accuracy at coarse level** if the taxonomy has coarse groups
- Gold: simulated answers with known injected labels + human-labelled sample in `evals/human/`
- Why macro-F1: classes are imbalanced; accuracy hides failures on rare error types

## Decision grader (tutor decision vs expert gold + alternatives)
- **Agreement with human grading**: accuracy and Cohen's κ on the human-labelled sample
- **False-penalty rate** = valid alternatives marked wrong / all valid alternatives → maps to "does not penalize valid alternatives" (target: low, e.g. ≤10%)
- **Miss rate** = wrong answers marked correct / all wrong answers
- Report both: a grader that accepts everything has 0% false penalties

## Reply scorer (LLM judge on MRBench dimensions: mistake identification, location, guidance, actionability …)
- **Per-dimension accuracy and quadratic-weighted κ** against MRBench human labels (ordinal Yes / To some extent / No)
- **Macro-F1** per dimension (the shared task reported these, so you can compare)
- Baseline: majority label per dimension

## Feedback generator (explanation + expert answer)
- **Faithfulness**: share of feedback claims supported by the item's expert labels / expert reply (LLM judge, claim-level)
- **Correctness of verdict**: feedback says right/wrong consistent with the grader output (deterministic check)
- **Helpfulness rubric** 1–5 with anchored levels (judge) + human spot-check on 20 items
- **Expert-answer leakage**: feedback contains the expert reply when it should only hint (if that's a design rule)

## Profile aggregator (end-to-end success criterion)
- **Top-1 weakness accuracy** on simulated tutors (target ≥ 80%) with 95% bootstrap CI
- **Top-3 hit rate**
- **False-weakness rate** on competent personas (should report "no dominant weakness")
- **Drills needed**: accuracy vs number of drills answered (curve) — tells the business how long the assessment must be

## LLM judges in general
- Judge vs human: κ (or weighted κ for ordinal), confusion matrix
- Score spread: if the judge gives the same score to >80% of items, it can't tell good from bad — fix the rubric
- Position/length bias check: swap order or pad length on 10 items, scores should not move
