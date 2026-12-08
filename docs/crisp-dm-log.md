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


## 2026-12-06 — Slice S2: Phase 5 → 1 (back-loop, decision)
- Trigger: DM-6 tuned `margin` on top-1, but the margin also applied to the gold profile; at 0.20 gold was "none" in 37 of 40 assessments, so top-1 0.875 sat below the always-"none" baseline 0.925
- Decision (user, D-20): no margin in the profile rule (k = 3, rate above the overall rate); DM-6 reports the majority baseline and the same-tutor ceiling with every result
- Result (dev, from cache, $0): top-1 0.55 (CI 0.40–0.70) vs baseline 0.675, ceiling 0.713; false-weakness 0.338 vs baseline 0.275. Not met, below baseline
- Open: ≥ 80% top-1 is above the ceiling on MRBench's repliers (user to decide whether the target changes); the fix for the scorer's "No" over-prediction is the next modelling step

## 2026-12-06 — Slice S2: Phase 5 → 1 → 3 (back-loop, decisions)
- Decisions (user, D-20 updated): profile rule k = 5 (was 3), no margin; DM-6 on clean gold (debatable human labels dropped from both profiles, as D-17)
- Data prep: blind Opus review of all 800 DM-6 assessment replies (`reply_label_review_dev_assess.jsonl`, $7.70); debatable 57 / 88 / 106 / 68 of 800
- Result (dev): top-1 0.525 (CI 0.375–0.675) = always-"none" baseline, ceiling 0.688; false-weakness 0.518. 13 of 19 mismatches invent a weakness for a tutor whose gold is "none" → reply scorer precision of "No" (phase 4): v8 few-shot built from the fewshot split, piloted; full run waits for budget
- Budget (user, D-19): raised to ≤ $50 at about $33.40 spent
- Phase 4 → 5 (reply scorer v8, few-shot): 2 runs each on the 320-reply subset, clean set: precision of "No" 0.731 / 0.722 / 0.702 / 0.762 vs v5 0.732 / 0.756 / 0.736 / 0.766; not kept, v5 stays. DM-6 unchanged (top-1 0.525 = baseline, false-weakness 0.518). Spend about $37.40 of ≤ $50
- Error analysis (same day, $0): read all 51 clean false "No" on gold "Yes" (v5 · Sonnet, 40 replies). 41 come from prompt wording: implicit identification 19, the v3 answer rule 12, the v5 first-mistake rule 9, other 1. Noise or math error 7; questionable gold 3. Candidate next step: v9 narrows the answer rule (not run). Report: `evals/results/reply_scorer/2026-12-06_error_analysis_false_no_yes.md`

## 2026-12-06 — Slice S2: Phase 4 ↔ 5 (false "No" fixed on dev) → Final test run
- Trigger: error analysis of false "No" (41 of 51 from prompt wording). Goal set by the user: iterate on prompts until fixed. Budget (user, D-19): ≤ $80, then ≤ $100
- Iterations (dev, 2 runs each, clean set): v9 answer rule narrowed (kept), v10 misdirected hint at most To some extent (kept), v11 carried-on correction counts (kept), v12 remind-only replies are actionability No (kept), v13 stopped, v14 one call per dimension (user's idea; not kept: F1 −0.05 to −0.07, 3× cost). Config `reply_scorer/v12`
- DM-6 dev: top-1 0.525 → 0.75, false-weakness 0.518 → 0.405; same-tutor gold-vs-gold 0.688 / 0.438, so the remaining error is sampling of 20-reply assessments
- Final test (user: "evaluate everything against the test set as planned"; hashes verified; nothing tuned on test): step grader 91.5%; explanation grader reviewed false penalty 6.3% (≤ 10% met), detection 94.8%; feedback v3 consistency 98.2% (100% not met), faithfulness 0.977; reply scorer clean F1 0.875 / 0.878 / 0.810 / 0.899 (met); DM-6 top-1 0.781, false-weakness 0.261 (both narrowly not met). Test label review frozen in `test_reply_label_review.sha256` ($9.61)
- Not on test: feedback reply cases (no test reply–drill overlap file; item 4 skipped by the user), D-10 drill framing
- Open (user): adopt the per-dimension rate + three-way flag framing instead of the top weakness (phase 1 back-loop, needs a bar); DM-6 targets vs the same-tutor ceiling. Spend about $76 of ≤ $100
- After the test run (dev only): v13 not kept (identification level, guidance −0.04, DM-6 dev worse 0.725 / 0.465; Expert identification rate 0.15 → 0.09). Prompt iteration stopped: DM-6 dev numbers are at the same-tutor ceiling, so no prompt change can show the targets on dev; the remaining fix is the profile framing (user decision). Spend about $80 of ≤ $100
- v15 (dev): kept — identification F1 0.83 → 0.88, precision 0.80 → 0.90, Expert identification rate 0.15 → 0.04 (gold 0.03); DM-6 dev top-1 0.65, false-weakness 0.395. **Declared before the test run:** v15 is the final reply scorer, selected on dev only; its test numbers replace v12's as the headline whatever they are, and v12's test numbers stay reported as an earlier final run (test has now been used twice, by two versions both chosen on dev)
- Test, v15 (final): reply scorer clean F1 0.910 / 0.879 / 0.836 / 0.862 (met); DM-6 top-1 0.844 (≥ 0.80 met), false-weakness 0.333 (≤ 0.20 not met; same-tutor gold-vs-gold 0.438 on dev). Spend about $87 of ≤ $100. Open (user): false-weakness target vs the ceiling, or the three-way flag framing (test: 1 of 18 "needs work" not in gold)

## 2026-12-06 — Slice S2: Phase 5 → 1 → 4 → 5 (back-loop, D-21)
- Trigger: DM-6 under D-20 on test (v15): top-1 0.844 met, false-weakness 0.333 not met; same-tutor gold-vs-gold top-1 0.667–0.688 and false-weakness 0.438, so D-20's "rate above the tutor's own overall rate" invents a top weakness for strong tutors even on human labels
- Decision (user, D-21, "Three-way flags, 30% bar"): per weakness a rate with a 95% Wilson interval vs a fixed 30% bar → needs work / fine / not enough evidence yet; reported = needs work. DM-6 target: flag agreement ≥ 0.80 (replaces top-1 ≥ 0.80); false-weakness ≤ 0.20 on needs work. `data/taxonomy.yaml` `profile_flag`; config `profile: bar 0.30, z 1.96`
- Phase 4: `profile_aggregator` rewritten (interval, flag, bar in output); eval adds flag agreement, opposite flags, flag baseline and ceiling; app shows the flag, interval and bar on the profile
- Result (scorer v15, from cache, $0), clean gold: dev flag agreement 0.85 (CI 0.794–0.906), false needs_work 0.042 (1 of 24), 0 opposite flags, top-1 0.90; test 0.828 (CI 0.75–0.898), 0.056 (1 of 18), 0 opposite, top-1 0.906. Baseline flag 0.506 / 0.461; ceiling 0.713 / 0.693. Both targets met on dev and test; 22 of 24 dev and 20 of 22 test mismatches are fine ↔ not enough evidence
- Caveat: the 30% bar was chosen after the user saw test numbers at 20 / 30 / 40%, so the D-21 test numbers are not fully clean; test has been read by scorer v12, v15 and this rule
- Open: D-10 drill framing unmeasured; feedback verdict consistency 98.2% on test (100% not met); diagnosis-family profile covered by unit tests only. Spend about $87 of ≤ $100

## 2026-12-06 — Slice S2: Phase 5 → 4 → 5 (feedback verdict reader)
- Trigger: feedback verdict consistency 98.9% dev / 98.2% test (target 100%); all 4 dev misses were judge misreadings, not wrong feedback
- Phase 4: reader `claude-haiku-5-5` → `claude-sonnet-5-5` (dev 99.2%), then `feedback_verdict_reader/v4` (+ To some extent is not a failure; dev 100%). Calibration 120 of 120 at each step. Generator v3 unchanged, texts from cache
- Result: dev 100% (380 of 380, met); test 99.6% (275 of 276; hashes verified): one real generator contradiction, not fixed (found on test). Test not fully clean: Haiku-reader test misses had been read before. Cost about $1.2; spend about $88 of ≤ $100

## 2026-12-08 — Slice S1: Phase 5 → 1 → 5 (back-loop, D-22: drill coverage rule)
- Trigger: the DM-1 coverage check asked for ≥ 3 gradable drills, a floor taken from D-4's "weakness reported after ≥ 3 occurrences", which D-20 and D-21 replaced
- Decision (user, D-22): an assessment counts when every error position has ≥ 3 drills and all 20 drills are explanation-gradable. ≥ 3 per position stays
- Phase 4: no change to `drill_selector` (it already puts described drills first); `evals/drill_selector.py` coverage rule changed
- Result (deterministic, $0; test hashes verified): selector coverage 100% on dev and test; random 20 falls to 9.8% dev / 5.6% test (was 83.4% / 79.4%). Results `2026-12-08_dev_det.json`, `2026-12-08_test_det.json`
- Caveat: the rule changed after test results had been read; the selector itself was not changed, so nothing was tuned
- Open: ≥ 3 per position is still not tied to the D-21 profile rule (position is not a profile weakness)

## 2026-12-08 — Slice S2: Phase 5 → 1 → 4 → 5 (back-loop, D-23: needs work from a 40% rate)
- Trigger: under D-21, 20 replies need 11 "No" (55%) before the whole interval clears 30%; on test 45% of flags were *not enough evidence* and 14% *needs work*. User: failing 40% or more is already *needs work*
- Decision (user, D-23): *needs work* when the rate is ≥ 40% (config `profile.needs_work_rate`) and the weakness shows in ≥ 3 drills (`profile.min_occurrences`, added the same day after 1 of 1 and 2 of 5 were flagged); *fine* stays "whole 95% interval below 30%"; DM-6 targets unchanged
- Phase 4: `profile_aggregator.flag` and its rationale text; app legend and deck; `walkthrough.json` profile block recomputed from the same evidence (deterministic)
- Result (scorer v15 from cache, $0; test hashes verified): dev flag agreement 0.812, false needs_work 0.188 (6 of 32); test 0.805 (CI 0.719–0.883), 0.111 (3 of 27). Both targets met, narrowly. Under D-21: dev 0.85 / 0.042, test 0.828 / 0.056
- Caveat: test had been read under D-21 and the effect of a 40% rate was estimated on dev before the run, so the test numbers are not clean
- The minimum changes nothing at 20 replies (same numbers on dev and test); at 5 replies false needs_work falls from 6 of 40 to 1 of 22 on dev
- Open: the 5-drill demo rehearsal in `docs/06_deployment/demo_script.md` has not been replayed under D-23; from its recorded counts the profile is unchanged

## 2026-12-08 — Slice S2: Phase 5 → 1 → 4 → 5 (back-loop, D-24: fine bar at 40%)
- Trigger: after D-23 the 30% bar decided only *fine*; a rate of 30–39% could never be *fine* or *needs work* with any number of drills. User: "so maybe 40?"
- Decision (user, D-24): *fine* when the whole 95% interval is below 40% (config `profile.bar` 0.30 → 0.40), the same line as `needs_work_rate`; *needs work* and DM-6 targets unchanged
- Phase 4: config only; no change to `profile_aggregator` code (docstring, tests, app legend and deck wording follow the config); `walkthrough.json` records bar 0.4
- Result (scorer v15 from cache, $0, no LLM calls; dev first; test hashes verified): flag agreement dev 0.812 → 0.863 (CI 0.781–0.931), test 0.805 → 0.859 (CI 0.766–0.938); false needs_work unchanged (0.188 / 0.111); 0 opposite flags at 20 replies. Baseline flag 0.619 / 0.609 (was 0.481 / 0.398), ceiling 0.75 / 0.724. The 30%-bar results are kept as `2026-12-08_{dev,test}_bar30_v15_claude-sonnet-5-5.json`
- Caveat: chosen after the D-21 and D-23 test results had been read, so the test numbers are not clean; 40% is not derived from data. Part of the gain is the baseline moving: more flags are *fine* on both sides
- Open: one opposite flag on dev at 10 replies (none under the 30% bar), not analysed; the 5-drill demo rehearsal is unchanged from its recorded counts (0–2 of 5 is still *not enough evidence*)
