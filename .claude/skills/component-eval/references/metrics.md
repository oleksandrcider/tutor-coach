# Metric menu for tutor-coach

Pick per component; adjust if the component design changes.

## Drill selector (deterministic)
- **Coverage**: every weakness can be observed ≥ 3 times in a drill set; error positions (early / middle / late step) represented
- **Balance**: max/min ratio of error-position counts vs the target distribution
- Why: a drill set where every error sits in the first step can't show a tutor who misses later mistakes

## Step grader (deterministic: tutor's step vs accepted step)
- **Unit tests** for the rule (exact match against the accepted step, D-6)
- **Minority-teacher rate**: share of tutor answers that match a step some teacher chose but not the majority — counted wrong under D-6, so report it
- Baseline: always pick the most common error position

## Explanation grader (LLM judge: tutor's explanation vs teachers' descriptions)
- **False-penalty rate** = held-out majority teacher descriptions judged "different" / all held-out descriptions → maps to "does not penalize valid alternatives" (target ≤ 10%)
- **Detection rate** = other drills' descriptions (same error category) judged "different" / all such items (target ≥ 80%, proposed)
- Report both: a judge that accepts everything has 0% false penalties
- Baselines: word overlap with the teachers' descriptions (threshold tuned on dev); "always same"

## Reply scorer (LLM judge on MRBench dimensions: mistake identification, location, guidance, actionability …)
- **Per-dimension F1 of "No"** ("No" vs the other two labels) with precision and recall — the target (D-16), because only "No" becomes a weakness (D-11)
- **Report binary only (D-17):** "No" vs the rest, with debatable MRBench labels set aside; the raw number goes on one line next to it. Weighted κ and 3-label macro-F1 are no longer reported
- Baseline: majority label per dimension (its F1 of "No" is 0)

## Feedback generator (explanation of the verdicts + teachers' annotation)
- **Faithfulness**: share of feedback claims supported by the drill, the teachers' step and descriptions and the reference solution (by construction for a template; an LLM version needs a claim-level check)
- **Correctness of verdict**: feedback says right/wrong consistent with the grader output (deterministic check)

## Profile aggregator (end-to-end success criterion)
- **Unit tests** on hand-built verdict histories (threshold k = 3, ties, "no dominant weakness")
- **Top-1 agreement** on MRBench's repliers as tutors: profile from the reply scorer's labels vs profile from the human labels, over 20-reply assessments (target ≥ 80%) with 95% bootstrap CI
- **False-weakness rate**: weaknesses in the predicted profile that the human-label profile doesn't have
- **Drills needed**: accuracy vs number of drills answered (curve) — tells the business how long the assessment must be

## LLM judges in general
- Judge vs human: confusion matrix, plus κ (weighted for ordinal) only where each item has a human label of its own (reply scorer vs MRBench); the explanation grader's reference is constructed, so it reports false penalty and detection instead
- Score spread: if the judge gives the same score to >80% of items, it can't tell good from bad — fix the rubric
- Position/length bias check: swap order or pad length on 10 items, scores should not move
