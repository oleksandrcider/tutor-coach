# CRISP-DM log

## 2026-11-29 — Project: Phase 1 → 2
- Exit criteria: all passed
  - 1.1 objective and who carries the cost: `docs/01_business_understanding/01_business_goals.md`; measurable success criteria (top-1 ≥ 80%; valid alternatives via explanation-judge false-penalty ≤ 10%): `02_high_level_requirements.md`, `03_data_mining_goals.md`
  - 1.2 resources, assumptions, constraints, out of scope, risks with impact + mitigation, cost-benefit: `02_high_level_requirements.md` → Risks, `04_project_plan.md`
  - 1.3 every success criterion mapped to a data mining task + metric + target (DM-1…DM-6); decisions D-1…D-7 recorded: `03_data_mining_goals.md`
  - 1.4 tools with reasons (Anthropic SDK, plain Python, Langfuse, Streamlit, D2) and slices S1 (find and explain the mistake) → S2 (reply quality): `04_project_plan.md`
- Key decisions: grade finding and explaining the mistake, not its cause (D-2); strategy dropped (D-1); only the majority teacher step counts (D-6); data: StepVerify + MRBench (MathDial part), LLM-written student solutions accepted (D-7)
- Open risks carried forward: LLM-written student solutions; small drill pool (~160); MRBench gives one label per reply, so human agreement on reply quality is unknown

## 2026-11-29 — Project: Phase 2 → Slice S1: Phase 3
- Exit criteria: all passed
  - 2.1 StepVerify and MRBench in `data/raw/` with `SOURCE.md` (revision, license, citation, hashes)
  - 2.2 schema from the real files; 2.3 distributions, teacher agreement (679 pairs), StepVerify ↔ MRBench overlap (139 problems); 2.4 quality issues Q1–Q8 with a decision each, incl. how profiles are checked without novice-tutor data: `docs/02_data_understanding/01_data_report.md`, `stats/stepverify.json`, `stats/mrbench.json`
- Key decisions: error category not graded (teachers agree 30%, κ 0.13); drill pool = solutions with ≥ 2 teachers and a majority step (162); splits grouped by problem; reply scorer calibrated on MRBench v3 dev MathDial part (224 dialogs, 1,792 replies, one label each); taxonomy written to `data/taxonomy.yaml`, no merges
- Open risks carried forward: small pool (162 drills, 15 without a description); LLM-written solutions have almost no arithmetic slips (1%); MRBench human agreement unknown

## 2026-11-30 — Slice S1: Phase 3 → 1 (back-loop)
- Trigger: no hand labelling is available, so judge references and the profile check must come from dataset annotations (new decision D-8)
- Changes in `docs/01_business_understanding/`:
  - DM-3: κ vs hand labels → false-penalty on held-out teacher descriptions (≤ 10%, unchanged) + detection on other drills' descriptions (≥ 80%, **proposed**)
  - DM-5: human spot-check removed; faithfulness and verdict consistency checked automatically
  - DM-6 and the success criterion: top-1 agreement measured on MRBench's 8 repliers as tutors (profile from the system's grades vs from human labels); diagnosis profile covered by aggregator unit tests
- Open: the detection target and the DM-6 redefinition await the user's confirmation

## 2026-11-30 — Slice S1: Phase 3 → 4
- Exit criteria (S1 items): all passed
  - 3.1 selection with reasons, incl. Q9 (2 drills where every majority teacher says there is no error, dropped after splitting): `docs/03_data_preparation/01_data_preparation.md`
  - 3.2 cleaning in `scripts/prepare_data.py`, row counts logged in `data/processed/SPLITS.md`
  - 3.3 taxonomy `data/taxonomy.yaml`; key per drill (majority step, descriptions, reference solution); explanation-grader reference items from annotations (dev: 109 held-out, 66 other-drill)
  - 3.4 `group_id` shared by StepVerify drills and MRBench items; 3.5 JSONL, re-run gives identical hashes; tests in `tests/test_prepare_data.py`
- Key decisions: pool 160 drills (fewshot 13 / dev 73 / test 74); test frozen incl. `explanation_refs_test.jsonl`; StepVerify and MRBench linked by `group_id` only, not joined row by row
- Open risks carried forward: held-out references are short (pessimistic false-penalty); other-drill negatives are easy (optimistic detection); diagnosis profile has no end-to-end check

## 2026-12-05 — Slice S1: Phase 4 → 1 (back-loop)
- Trigger: explanation grader v1 pilot (10 dev items, 3 labels): 3 of 5 held-out teacher descriptions judged "partly"; the gold (D-8) only says "different" or not, so "same" vs "partly" can't be measured, and the profile needs a yes/no
- Change: `explanation_verdict` is now [same, different] in `data/taxonomy.yaml`; DM-3 is a binary classification; a vague explanation counts as "different" (user decision)
- Open risk: terse but correct descriptions may now be judged "different" — watched through the false-penalty rate

## 2026-12-05 — Slice S1: Phase 5 → 1 (back-loop)
- Trigger: feedback_generator template v1 scores 100% faithfulness and 100% verdict consistency on 276 dev feedbacks (`evals/results/feedback_generator/2026-12-05_dev_template-v1.json`), but by construction: a template only copies its sources, so DM-5's metrics don't measure feedback quality
- Change (user decision, D-9 in `03_data_mining_goals.md`): template v1 accepted for S1; both metrics kept as regression checks; the feedback's verdict errors are the graders' (explanation grader false penalty, DM-3); usefulness to a novice is a stated limitation
- Also 2026-12-05: explanation grader on prompt v4; review of the explanation-grader references planned for S2 (`04_project_plan.md`)
- Open risk: feedback shows inaccurate teacher notes and reference solutions with mismatched names (StepVerify), unmeasured

## 2026-12-05 — Slice S1: Phase 4 → 5
- Exit criteria (S1 items): all passed
  - 4.1 technique and model per component with reasons: `src/tutor_coach/registry.yaml`, `docs/04_modeling/01_architecture.md`; explanation grader model by measured comparison on dev (Haiku 30.3% / 97.0%, Sonnet 27.5% / 98.5%, Opus 28.4% / 98.5%, CIs overlap → Haiku): `evals/results/explanation_grader/calibration_log.md`
  - 4.2 splits by `group_id`, test hash verified (3 files OK); metric / baseline / target per component in `03_data_mining_goals.md`; judge references from annotations (`explanation_refs_*.jsonl`)
  - 4.3 all 5 components have contract, version, span, test, eval file, registry entry (`evals/profile_aggregator.py` is a stub until S2, unit tests for S1); one drill traced end to end through `src/tutor_coach/pipeline.py` (drill → step_grader, explanation_grader, feedback_generator, linked by `trace_id` / `parent_id`)
  - 4.4 dev metrics vs baselines in `docs/05_evaluation/01_eval_summary.md`; judge calibration in `docs/05_evaluation/02_judge_calibration.md` (confusion matrix, spread, bias checks 1/1/1 flips on one borderline item, model comparison); architecture docs in sync
- Key decisions: explanation grader stays on prompt v4 + Haiku (v5 anchors not kept: lower false penalty from accepting notes that name no error); κ not used for the explanation grader (constructed reference); feedback template v1 accepted (D-9)
- Open risks carried forward: false penalty 30.3% vs ≤ 10% (reference-limited; review planned in S2); diagnosis profile has no end-to-end check; Langfuse export untested (keys not in `.env`); verdicts on borderline notes unstable

## 2026-12-05 — Slice S1: Phase 5 → Slice S2: Phase 3
- S1 evaluation items: below-target metric explained (`03_error_analysis.md`); leakage checked (no `group_id` shared across splits, v5 anchors from the few-shot split, few-shot drills unused elsewhere, test never run); back-loops recorded above
- Decision: iterate — slice S2 (reply quality) next, starting with the planned review of the explanation-grader references and the reply scorer (DM-4); final test runs only after S2
- Open for the user before S2: detection target (proposed ≥ 80%) and DM-6 on MRBench repliers (proposed); whether "To some extent" counts as a reply weakness; reply drills from MRBench conversations or StepVerify drills
- 2026-12-05, after the gate: Langfuse export verified with one drill (trace nested as locally; generation has model, prompt version, tokens, cost; no input/output sent). Fixed: cache hits are exported with cost 0, and local records store `langfuse_trace_id`. The "Langfuse export untested" risk above is closed
