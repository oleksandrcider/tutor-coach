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

## 2026-12-05 — Slice S2: Phase 3 → 1 (back-loop, decisions)
- Trigger: S2 can't start data preparation for the reply scorer until three open questions from the S1 gate are decided
- Decisions (user, `03_data_mining_goals.md`):
  - D-10: reply question on the same StepVerify drill (one drill type); reply scorer calibrated on MRBench labels, unmeasured on StepVerify replies (limitation)
  - D-11: only "No" counts as a reply weakness
  - D-12: detection ≥ 80% and DM-6 on MRBench's 8 repliers confirmed
- Open risk: domain shift between MRBench dialogues (with history) and StepVerify drills (no history) for the reply scorer

## 2026-12-06 — Slice S2: Phase 3 → 4
- Exit criteria (S2 items): all passed
  - 3.1 selection: MRBench MathDial reply items (dev 106 / 848 replies), reply references, DM-6 assessments, with reasons: `docs/03_data_preparation/01_data_preparation.md` (S2 sections)
  - 3.2 cleaning in `scripts/prepare_data.py`, counts in `data/processed/SPLITS.md`; Q10 (v3 has no reference solution) in `docs/02_data_understanding/01_data_report.md`
  - 3.3 taxonomy: reply dimensions and labels; `teacher_note_review` added. Gold per judge from annotations: reply scorer = MRBench labels; D-10 subset = 13 *close* dialogues (`evals/gold/reply_drill_overlap_dev.jsonl`; a selection read by Claude at the user's request, not grading labels); explanation-grader references reviewed blind (D-14)
  - 3.4 `group_id` shared across datasets; reply refs link drills within the same split (tested)
  - 3.5 JSONL, re-run from raw gives identical hashes (checked); new test files frozen with the S1 hashes unchanged (`test.sha256`); the LLM review of test notes frozen in `test_reviews.sha256` (reproducible from the cache, not from raw)
- Metrics and protocols fixed before any run: DM-4 adds macro-F1 vs majority baseline and "No" precision / recall; D-10 check; DM-6 protocol with margin chosen on dev (`03_data_mining_goals.md`)
- Key decisions: D-13 MRBench labels not filtered up front; D-14 blind review of teacher notes by `claude-opus-5-5`
- Result of D-14 on dev: explanation grader v4 false penalty 30.3% raw → 12.1% reviewed (CI 4.5–19.7, n 66); detection 97.0% → 96.4%
- Open: whether the ≤ 10% target applies to the reviewed number (user, phase 1); reviewer and grader are both LLMs, so their agreement isn't independent; test overlap dialogues not yet read for the D-10 test check

## 2026-12-06 — Slice S2: Phase 4 → 1 (back-loop, decision)
- Trigger: D-14 review — explanation grader v4 false penalty 30.3% raw vs 12.1% reviewed (dev, CI 4.5–19.7)
- Decision (user, D-15 in `03_data_mining_goals.md`): the ≤ 10% target applies to the reviewed references; the raw number is reported alongside
- Status: dev point estimate 12.1% is above target (CI includes it); final verdict from the test run
- Open risk: reviewer and grader are both LLMs, so the reviewed number may be optimistic

## 2026-12-06 — Slice S2: Phase 4 → 1 (back-loop, decision)
- Trigger: before building the reply scorer, the DM-4 target (weighted κ ≥ 0.6 on identification and guidance) was checked against the profile: it covered 2 of the 4 dimensions that feed the profile (D-1), and weighted κ treats To some extent ↔ No as a near miss although only "No" counts (D-11)
- Decision (user, D-16): F1 of "No" ≥ 0.7 on each of the four dimensions; weighted κ and macro-F1 vs majority baseline reported; the scorer keeps all three labels
- Set before any reply-scorer run; dev "No" share: identification 17%, location 31%, guidance 21%, actionability 27%

## 2026-12-06 — Slice S2: Phase 5 → 1 (back-loop, decision)
- Trigger: error analysis of reply scorer v5 · Sonnet. Of 30 disagreements read, 14 had debatable MRBench labels: 43% of false "No" and 44% of missed "No" in the sample, none of 26 correct "No". Raw F1 of "No" 0.728 / 0.739 / 0.667 / 0.769, estimated 0.825 / 0.833 / 0.779 / 0.854 with debatable labels set aside
- Decision (user, D-17): reply-scorer results are reported as binary only (F1, precision, recall of "No"), with debatable labels set aside; the raw number stays as one line; weighted κ and 3-label macro-F1 dropped. Replaces D-13 (no filter) and the reported metrics of D-16
- Open risk: debatable labels are identified by a Claude reader on a sample, and the scorer is also Claude, so the set-aside number may be optimistic; method for full dev and test still to be chosen

## 2026-12-06 — Slice S2: Phase 4 → 1 (back-loop, decision)
- Trigger: design discussion of the feedback generator before wiring reply quality into it. D-9 accepted template v1 and said to revisit "only if the feedback gets generated text"
- Decision (user, D-18 in `03_data_mining_goals.md`): the feedback is fully LLM-generated text; verdicts stay structured fields for the profile. DM-5's metrics and targets are unchanged (verdict consistency 100%, faithfulness ≥ 0.90) and are now measured by two LLM judges; template v1 is the baseline
- Protocol fixed before any run (`03_data_mining_goals.md`, evaluation protocols): inputs, both metrics, judge calibration on template texts with injected errors (no hand labels, D-8), judge acceptance thresholds (proposed)
- Open risks: judge calibration on template text is optimistic for generated prose; a wrong grader verdict gets a fluent justification; usefulness to a novice unmeasured

## 2026-12-06 — Slice S2: reply scorer done on dev (Phase 4 ↔ 5)
- Evidence: `docs/05_evaluation/01_eval_summary.md` (reply_scorer section), `docs/05_evaluation/03_error_analysis.md`, results in `evals/results/reply_scorer/`
- Selected: prompt v5 on `claude-sonnet-5-5`, effort low. Iterations v1–v7 on the 320-reply dev subset: v2 definitions, v3 answer rule, v5 actual-mistake rule kept; v4 reference, v5 · high, v6, v7 not kept. Run-to-run noise measured (±0.05 F1)
- Clean set (D-17): blind review of MRBench labels by `claude-opus-5-5`, prompt `reply_label_review/v2` (debatable only when another label is clearly more defensible; 8–13% of labels). The v1 review (looser) set aside 81% of Sonnet's disagreements and was dropped as too circular
- Result on the dev clean set: F1 of "No" 0.831 / 0.838 / 0.820 / 0.833, precision 0.73–0.75, recall 0.93–0.95, κ 0.75–0.78; target ≥ 0.7 met on all four dimensions (user marked done)
- Open: test run (review test labels with v2 first, then freeze, then score); reviewer and scorer are both Claude, so the clean number may still be optimistic; precision of "No" (~0.75) means about 1 in 4 reply weaknesses on clear labels is false; DM-6 profile eval and app wiring not done

## 2026-12-06 — Slice S2: Phase 5 → 1 (back-loop, decision)
- Trigger: closing open items. Spend so far about $21.90 of ≤ $30; remaining paid runs (DM-6 dev scoring ~$4.90, D-10 check ~$0.60, test label review ~$12.40, test scoring ~$4.60) cost about $22.50 at list price, about $11.30 with the Batch API
- Decision (user, D-19 in `03_data_mining_goals.md`): budget raised to ≤ $35; no Batch API
- Open: at list price the test review and test scoring (~$17) don't fit after the dev runs; decision pending

## 2026-12-06 — Slice S2: open items closed (Phase 4 ↔ 5)
- Scope (user): DM-6 profile eval on dev, reply scorer wired into the app, docs. Skipped by the user: D-10 drill-framing check, reading the test overlap dialogues, the test run (test label review + scoring). So S2 has no test numbers; dev numbers are final and tuned on
- DM-6 (dev, 40 assessments, $2.77): margin 0.20 chosen by top-1; top-1 0.875 (CI 0.775–0.975) meets ≥ 0.80 but is below the always-"none" baseline 0.925; false-weakness 0.625 (5 of 8) misses ≤ 0.20. Cause: scorer over-predicts "No" about 2× on the affected tutors (`03_error_analysis.md`). Protocol flaw noted: margin applies to both profiles, so tuning it by top-1 favours "none"
- Wiring: pipeline runs the reply scorer on the drill (D-10 framing, unmeasured); ratings reach feedback (structured field) and the profile (4 reply weaknesses); app shows ratings to the tutor and the rationale to the expert. Tests now block real API calls
- Open risks: reply-scorer accuracy in drill framing unknown; reply weaknesses in the profile have a high false-weakness rate on dev
- Result, same day (dev, n 380, `docs/05_evaluation/01_eval_summary.md`): judges calibrated (reader v3 120 of 120 stated verdicts; faithfulness judge 3.3% clean texts flagged, 120 of 120 injected errors, both Haiku · high). Generator `feedback_generator/v3` · Haiku · high: verdict consistency 98.9% (CI 97.9–99.7; target 100%, not met; at least 2 of the 4 mismatches are reader errors), faithfulness 0.972 (target met). v1 69.5% → v2 92.4% → v3 96.6% → v3 · high 98.9%; v4 not kept
- Decision (user, same day): the app shows the LLM feedback (`prompts.feedback_generator: feedback_generator/v3`) at 98.9% against the 100% target; the tutor's feedback panel is text only, the expert page shows the same text with model and prompt version. Target stays 100% and is reported as not met
- Open: final numbers on test; judge bias checks; model comparison for the generator

