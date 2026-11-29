# CRISP-DM log

## 2026-11-29 — Project: Phase 1 → 2
- Exit criteria: all passed — `01_business_goals.md`, `02_high_level_requirements.md`, `03_data_mining_goals.md`, `04_project_plan.md` (all in `docs/01_business_understanding/`)
- Checklist change: "milestones against the deadline" dropped; dated milestones intentionally left out, slice order (S1 diagnosis → S2 strategy + alternatives → S3 reply quality) is the schedule
- Key decisions: profile covers diagnosis, strategy and reply quality; intention shown in feedback only, not graded; ~20-drill assessment; targets agreed (top-1 weakness ≥ 80%, false-penalty ≤ 10%, judge κ ≥ 0.6, error-type macro-F1 ≥ 0.70, faithfulness ≥ 0.90, false-weakness ≤ 20%, k = 3)
- Stack: Anthropic API (≤ $30 budget), plain-Python pipeline, Langfuse, Streamlit; model per component chosen in phase 4.1 by measured comparison
- Open risks carried forward: MRBench/BRIDGE overlap (leakage); single expert label per item (valid alternatives); simulated tutors only, same provider as graders; eval cost vs budget; licensing/privacy risk no longer listed in requirements — record license and citation in phase 2.1

## 2026-11-29 — Project: Phase 2 → Slice S1: Phase 3
- Exit criteria: all passed — `docs/02_data_understanding/01_data_report.md` (+ `stats/`, `figures/`), `data/raw/{bridge,mrbench}/SOURCE.md`, scripts `scripts/audit_{bridge,mrbench,overlap}.py`; Q12 (short conversations) added during the gate
- Key findings: two experts on the same conversation agree on error type 59.8% (κ 0.37, 4 graded types) and on strategy 26.7% (κ 0.10); `diagnose` = expert unsure; official BRIDGE splits leak (131 sessions, 344 rows); all 108 Bridge-sourced MRBench dialogs are BRIDGE conversations (89 labelled); MRBench v3 test unlabelled
- Key decisions (taxonomy T-1..T-5, `data/taxonomy.yaml`): 4 graded error types (guess, misinterpret, careless, right-idea); `diagnose` and `imprecise` not graded; strategy graded as acceptable set; free-text error rows dropped; guess/right-idea kept separate
- Open risks carried forward: guess↔right-idea boundary (18 of 39 expert disagreements) will drive grading errors; strategy has no reliable single gold; MRBench has one label per response (no annotator agreement); simulated tutors still to be built

## 2026-11-29 — Slice S1: Phase 3 → 1 → 3 (back-loop)
- Trigger: while preparing S1 data, free-text tutor reasoning was judged too unstructured for reliable parsing (DM-2 target error-type macro-F1 ≥ 0.70); no metric yet — design-time back-loop
- Change (phase 1): decision D-5 in `03_data_mining_goals.md` — tutors answer four guided questions (what went wrong / why / what next and why / reply); no taxonomy labels shown before answering; option "pick from a list" rejected (blind guess = 25%, inflates profile)
- Phase 3 updates: form wording in `src/tutor_coach/drill_form.yaml` (single source for app, simulated tutors, human sample); human sample regenerated with the four questions (still unfilled); `tests/test_drill_form.py` blocks label words in the form; test split unchanged (hashes identical)

## 2026-11-29 — Slice S1: Phase 3 → 4
- Exit criteria (S1 scope): all passed — `docs/03_data_preparation/01_data_preparation.md` (select, clean with row counts, conv_id, group splits, frozen test), `docs/03_data_preparation/02_simulated_tutors.md`, `data/processed/` (+ `SPLITS.md`, `test.sha256`), `data/simulated/answers/s1_dev_v3.*`; 14 tests passing; reruns give identical hashes
- Scoped passes: alternatives cover error type only (strategy alternatives in S2); "matches component contracts" checked only as taxonomy-conformant field names — contract match verified in phase 4.3
- Key results: 431 BRIDGE items (371 diagnosis-gradable), 313 MRBench dialogs; split by connected group (session + MRBench match + MathDial problem), dev/test balanced per error type; 300 simulated answers (15 personas, $0.07, Haiku 5.5), realization 20/20 (Claude spot-check, not human)
- Iteration inside phase 3: simulated-tutor prompt v2 → v3 after label words appeared in 28.7% of answers and a keyword baseline reached 0.727 (> parser target 0.70); v3: 1.3% and 0.580
- Open risks carried forward: perfect-system ceiling vs planned weakness is 86.7% (P11, P12 — 20 drills too few to show a 0.5–0.65 weakness reliably) — report profile accuracy vs planned and vs realized; parser must clearly beat keyword baseline 0.58; human sample still unfilled; test-split simulated population not yet built
