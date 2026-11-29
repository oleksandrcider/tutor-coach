# Simulated tutors — slice S1 (diagnosis)

Synthetic novice tutors whose true weakness is known, used to evaluate the profile aggregator (DM-6, target: top-1 weakness ≥ 80%). Produced 2026-11-29 with the `simulate-tutors` skill.

```bash
uv run python scripts/simulate_tutors.py          # generate (cached; re-runs cost $0)
uv run python scripts/validate_simulation.py s1_dev_v3
uv run pytest tests/test_simulation.py
```

Final run: `data/simulated/answers/s1_dev_v3.jsonl` (+ `.manifest.json`, `.validation.json`, `.spotcheck.json`).

## Design

- **15 personas** (`data/simulated/personas.yaml`): each of the 4 diagnosis weaknesses (`misdiagnoses:<guess|misinterpret|careless|right-idea>`, added to `data/taxonomy.yaml`) appears 3 times at error rates 0.8 / 0.65 / 0.5; the 0.5 personas also carry a weaker secondary weakness (0.3). Near-miss pairs: guess↔right-idea (P01/P07), careless↔misinterpret (P04/P10). 3 competent personas (gold `none`). Random base errors 10–15% on all other drills.
- **20 dev drills per persona**, 5 per graded error type (D-3), drawn with the persona's seed — 300 answers.
- **Gold is decided in code**, never by the LLM: for each drill the script decides what the persona *believes* caused the error (an expert-accepted label, or the persona's wrong label). An answer counts as injected only if the believed label is not accepted by any expert for that conversation.
- **The LLM only writes** the four drill-form answers (D-5) from that belief, in one of 5 voices (terse, reflective, hedging, enthusiastic, simple English). Beliefs are given in plain words, three paraphrases per type chosen with a seed — never the label name or BRIDGE's definition text.
- **Generator:** `claude-haiku-5-5`, prompt `prompts/simulated_tutor/v3.md`, effort `low`. Graders must not use this model (recorded in the manifest).

## Run summary

| | |
|---|---|
| Answers | 300 (15 personas × 20) |
| Injected misdiagnoses | 77 (top weakness 37, secondary 6, random base 34) |
| Cost | $0.069 (v3 run); whole development incl. v2 and pilots ≈ $0.14 |
| Tokens | 291k in / 76k out |

## Validation

### 1. Is the planned weakness actually dominant? (ceiling for any system)

A perfect parser plus a simple aggregator (most misdiagnosed true type, ≥ 3 times, no tie) recovers the planned weakness for **13 of 15 personas (86.7%)**:

| Persona | Planned | Present in the generated plan | Why |
|---|---|---|---|
| P11 | misdiagnoses:misinterpret (0.65) | none | weakness fired on only 2 of its 5 drills |
| P12 | misdiagnoses:misinterpret (0.5) | misdiagnoses:right-idea | secondary weakness (0.3) fired 3×, main one 2× |

This is sampling noise from 5 drills per type, not a generation bug — and a business-relevant finding: with a 20-drill assessment, even a perfect system cannot exceed ~87% against the tutor's underlying tendency. Profile accuracy is therefore reported two ways: against the **planned** weakness (business view, ceiling 86.7%) and against the **realized** weakness in the answers (system view, ceiling 100%).

### 2. Artefacts: label words and a keyword baseline

| Check | v2 prompt | v3 prompt (final) |
|---|---|---|
| "why" answers containing label words (guessed, careless, right track, …) | 86 / 300 (28.7%) | 4 / 300 (1.3%) |
| Keyword baseline accuracy (believed type from "why") | 0.727 | **0.580** |
| Majority-class accuracy | 0.27 | 0.27 |

v2 told the model to avoid category names, yet it still wrote "guessed" in 43 of its guess answers; a keyword rule then scored 0.727 — above the parser target (0.70), which would have made parser scores meaningless. v3 lists the banned words explicitly. The remaining keyword signal is mostly genuine meaning, not leakage: careless is still recognised at 0.88 because people naturally describe it as a "slip" or "rushing". **The reasoning parser must clearly beat 0.58** on this data.

Length is not a signal: mean "why" length 43–46 words for every believed type; 43.6 (injected) vs 45.3 (clean).

### 3. Realization spot-check (blind)

20 answers (10 injected, 10 clean, seed 20261129) were read without labels and classified by cause, then compared with the believed type: **20 / 20 realized (100%)**, above the 90% bar. 4 of the 20 were ambiguous to the reviewer (e.g. "unsure what the question is asking … gave a quick answer" — guess or misinterpret).

Reviewer: Claude (Opus 5.5), blind to labels — **not a human review**, and an LLM reading resembles what the parser will do. The human-labelled sample (`evals/human/s1_tutor_answers.jsonl`) remains the independent check.

## Limitations

- **Upper bound.** Simulated tutors are cleaner and more consistent than real novices: each "why" answer expresses exactly one cause. Real tutors mix causes, write off-topic, or leave fields thin. Results on simulated tutors are an optimistic upper bound.
- **Same provider.** Only Anthropic models are allowed (04_project_plan.md), so generator and graders differ by model tier, not provider.
- **Drills reflect BRIDGE.** Some drills end with a non-mathematical student turn ("Done", "yes"); simulated tutors still had to diagnose them, as a real tutor would.
- **Dev only.** All 300 answers use dev drills (`tests/test_simulation.py`); a separate test-split population is needed for the final evaluation.
