# Evaluation summary

One row per component metric (`component-eval` skill). Results files: `evals/results/<component>/`. Dev numbers while iterating; test numbers only from final runs.

| Component | Metric | Score | Baseline | Target | n | Split | Verdict |
|---|---|---|---|---|---|---|---|
| drill_selector | Coverage: every position ≥ 3 and ≥ 3 gradable drills | 100% | 83.4% (random 20) | 100% (DM-1) | 500 assessments | dev | met |
| drill_selector | Gradable (described) share | 100% | 90.6% | — | 500 | dev | — |
| drill_selector | Max position-share deviation from pool | 1.9 pts | 10.1 pts | — | 500 | dev | — |
| step_grader | Verdicts consistent with the D-6 key | 100% | — | 100% (correct by construction) | 208 teacher answers | dev | met |
| step_grader | Real teachers' steps marked correct | 87.5% (CI 82.7–91.8) | naive tutors 12–23% | — (reported, D-6) | 208 | dev | — |
| explanation_grader | False penalty (held-out teacher judged *different*) | 21.1% (CI 13.8–29.4), v6 · high (v4: 30.3%) | word overlap 34.9%; always-same 0% | reported only (target is on the reviewed number, D-15) | 109 | dev | raw: gold-limited, see below |
| explanation_grader | Detection (other drill's text judged *different*) | 95.5% (CI 89.4–100), v6 · high (v4: 97.0%) | word overlap 78.8%; always-same 0% | ≥ 80% (agreed, D-12) | 66 | dev | met |
| explanation_grader | False penalty, **reviewed references** (D-14) | 4.5% (CI 0–10.6), v6 · high (v4: 12.1%) | — | ≤ 10% (applies here, D-15) | 66 | dev | met (point estimate; CI upper bound 10.6%). More lenient than v4, see below |
| explanation_grader | Detection, reviewed references (D-14) | 94.6% (CI 87.5–100), v6 · high (v4: 96.4%) | — | ≥ 80% | 56 | dev | met |
| feedback_generator | Verdict consistency: verdicts a blind reader recovers from the text equal the graders' (LLM version v3 · high, D-18) | 98.9% (CI 97.9–99.7), 376 of 380 | template v1: 100% by construction | 100% | 380 | dev | **not met**: 4 feedbacks differ, at least 2 of them misreadings by the judge (below). Judge calibrated on constructed texts only |
| feedback_generator | Faithfulness: supported claims / claims, by a claim-level judge (LLM version v3 · high) | 0.972 (CI 0.965–0.978), 2,675 claims; 82.1% of feedbacks with no unsupported claim | template v1: 100% by construction (1,798 claims, 276 feedbacks, re-run 2026-12-06) | ≥ 0.90 | 380 | dev | met. Judge calibrated on constructed texts only |
| reply_scorer | F1 of "No", per dimension: identification / location / guidance / actionability | 0.615 / 0.644 / 0.526 / 0.614, v1 | 0 (majority "Yes") | ≥ 0.7 each (D-16) | 848 | dev | **not met** on any dimension |
| reply_scorer | F1 of "No", per dimension, current (v5 · Sonnet) | 0.728 / 0.739 / 0.667 / 0.769 | 0 | ≥ 0.7 each (D-16) | 320 (iteration subset, 1 run) | dev | met on 3 of 4; guidance below. Not yet confirmed on all 848 |
| reply_scorer | **F1 of "No" on the clean set** (labels the blind Opus review v2 judged clear, D-17), current v5 · Sonnet | **0.831 / 0.838 / 0.820 / 0.833**; precision 0.75 / 0.75 / 0.73 / 0.75, recall 0.94 / 0.95 / 0.93 / 0.94; binary κ 0.78 / 0.76 / 0.76 / 0.75 | 0 | ≥ 0.7 each (D-16) | 294 / 287 / 280 / 292 of 320 labels kept | dev | **met on all four; component done on dev (2026-12-06)**; no test run (skipped by the user). Review set aside 46% of Sonnet's disagreements, close to the 43% from Claude's hand reading. Raw: 0.728 / 0.739 / 0.667 / 0.769 |
| reply_scorer | F1 of "No" with debatable gold labels set aside (estimate, v5 · Sonnet) | 0.825 / 0.833 / 0.779 / 0.854 | — | reported next to raw (like D-15) | 320, rates from 40 replies read | dev | estimate: 43% of false and 44% of missed "No" in the sample had debatable gold, 0% of correct "No"; see 03_error_analysis.md |
| reply_scorer | Macro-F1 over 3 labels / weighted κ, per dimension (reported) | 0.40 / 0.48 / 0.36 / 0.42; κ 0.37 / 0.45 / 0.36 / 0.40 | macro-F1 0.29 / 0.24 / 0.24 / 0.24 | beat baseline | 848 | dev | beats baseline |
| profile_aggregator | Top-1 agreement (DM-6), reply weaknesses, scorer v5 · Sonnet vs MRBench human labels | **0.875** (CI 0.775–0.975) at margin 0.20 | **0.925** (always "none") | ≥ 0.80 | 40 assessments × 20 replies | dev | target met but **below the baseline**: the gold profile is "none" in 37 of 40, so top-1 says little |
| profile_aggregator | False-weakness rate (DM-6) | **0.625** (5 of 8 reported; CI 0.25–1.0) at margin 0.20; 0.338 at margin 0 | — | ≤ 0.20 | 40 assessments | dev | **not met**: the scorer marks about twice as many "No" as the annotators on the affected tutors |

## drill_selector

Deterministic (`evals/drill_selector.py`, result `2026-11-30_dev_det.json`; same on test: coverage 100%, deviation 1.6 pts). Same seed gives the same assessment (checked on 20 seeds).

- Dev pool: 73 drills (first 17 / middle 40 / late 16), 66 with a teacher description. Seats per 20-drill assessment: 5 / 11 / 4.
- **Exposure is uneven by design.** The 7 undescribed drills are never used (described drills are enough); the most-used drill appears in 184 of 500 assessments, because first- and late-position pools are small. A tutor can take 3 disjoint assessments from dev before drills repeat.
- **Why not higher / what it doesn't show:** coverage only says each weakness *can* show up ≥ 3 times; whether 20 drills are enough to detect it is DM-6's question.

## step_grader

Deterministic exact match (`evals/step_grader.py`, result `2026-11-30_dev_det.json`); unit tests in `tests/components/test_step_grader.py`.

- **Real answers:** every teacher annotation of the 73 dev drills (208) is graded as if a tutor had given it. 26 (12.5%) are marked wrong because they are minority steps; 19 of those 26 are one step off (13 one step too early). This is the price of D-6: a careful person who reads the mistake as starting one step earlier is marked wrong. The grader flags these answers (`matches_minority_teacher`) so feedback can say the reading is defensible.
- **Optimistic:** each teacher is also part of the majority that defines the key, so 87.5% overstates how often an independent careful reader would match it.
- **Baselines:** a tutor who always picks the first step gets 23%, the second-to-last step 22%, a random step 12%. The drills separate a careful reader from guessing.

## explanation_grader

LLM judge (`claude-haiku-5-5`, prompt v6, reasoning effort high since 2026-12-06; v4 at low effort before), binary verdict same / different (a vague explanation counts as *different*). Gold from teachers' annotations (D-8): `data/processed/explanation_refs_dev.jsonl`. Results: `evals/results/explanation_grader/`.

| Version | Change | False penalty (CI) | Detection (CI) | n | Kept? |
|---|---|---|---|---|---|
| v1 | Task + 3 labels (same / partly / different) | 0/5 | 5/5 | 10 (pilot) | replaced: "partly" can't be checked against the gold (back-loop 2026-12-05) |
| v2 | Same text, binary labels | 28.4% (20.2–36.7) | 90.9% (83.3–97.0) | 175 | replaced by v4 |
| v3 | v2 + label definitions (what counts as same / different) | 34.9% (26.6–44.0) | 98.5% (95.5–100) | 175 | **no**: false penalty worse; config stays on v2 |
| v4 | v3 with the vagueness clause narrowed: a short text is *same* if, read with the step, it can only mean the teachers' error; *different* only if it names no error | 30.3% (22.0–38.5) | 97.0% (92.4–100) | 175 | replaced by v6 · high on 2026-12-06; before that kept: detection up beyond v2's CI; false penalty within v2's CI, and 6 of its 9 new failures are notes that name no error (the binary rule's *different*) |
| v5 | v4 + 3 anchor examples from the few-shot split | 24.8% (17.4–33.0) | 93.9% (87.9–98.5) | 175 | no: the drop in false penalty comes from accepting 4 notes that name no error; other-drill texts accepted 2 → 4 |
| v6 | v4 + the drill's reference solution in the input (targets reasoning slips on the reviewed set) | 30.3% (22.0–38.5); reviewed 10.6% (4.5–18.2) | 95.5% (89.4–100); reviewed 94.6% (87.5–100) | 175 / 122 | **no**: one item each way. Fixed 1 ("6 burgers sold"), broke 1 held-out and 1 other-drill (accepted "added instead of subtracted" for a step that subtracts); the situps slip it targeted is unchanged |
| v4 · effort high | v4 with reasoning effort high instead of low | 25.7% (17.4–33.9); reviewed 9.1% (3.0–16.7) | 93.9% (87.9–98.5); reviewed 92.9% (85.7–98.2) | 175 / 122 | no: v6 · high beats it on all four numbers |
| v6 · effort medium | v6 with effort medium | 25.7% (18.3–33.9); reviewed 9.1% (3.0–16.7) | 97.0% (92.4–100); reviewed 96.4% (91.1–100) | 175 / 122 | step between low and high |
| v6 · effort high | v6 with effort high | 21.1% (13.8–29.4); reviewed **4.5% (0–10.6)** | 95.5% (89.4–100); reviewed 94.6% (87.5–100) | 175 / 122 | **yes, current** (user decision 2026-12-06): meets both targets on reviewed dev; raw against v4: 11 fixed, 2 broken (sign test p ≈ 0.02); more lenient, see below |
| v4 · Sonnet | model comparison | 27.5% (19.3–35.8) | 98.5% (95.5–100) | 175 | no: within Haiku's CIs, $0.51 vs $0.03 |
| v4 · Opus | model comparison | 28.4% (20.2–37.6) | 98.5% (95.5–100) | 175 | no: within Haiku's CIs, $0.94 vs $0.03 |

- **Verdicts:** held-out 78 same / 31 different; other-drill 60 different / 6 same. No errors; $0.028 for the run.
- **Why false penalty is high:** 29 of the 37 failures trace to the gold, not the grader (`03_error_analysis.md`). Teacher descriptions are often vague ("misunderstood phrase"), describe a different aspect of the step than the other teacher, or contain no mistake at all, so "two majority teachers describe the same mistake" fails for about a quarter of held-out pairs. The grader's own errors are 5 too strict and 3 too lenient.
- **What this means:** against this gold, even a perfect grader would score about 24% false penalty, so the ≤ 10% target can't be shown with these references. Shorter-text filters don't change the rate (25% at every cut-off); pairs whose teachers share an error category score 22% vs 36%.
- **v3 (label definitions), not kept.** Detection rose 90.9% → 98.5% (2 of 3 too-lenient cases and all 3 generic-fit cases now *different*), but false penalty rose 28.4% → 34.9%. On the 83 held-out pairs not tagged as bad gold it went 5 → 18 penalised. The "too vague to tell which error is meant" clause made the grader reject short but correct texts ("Not all costs were included", "weight of the box", "Added an extra amount on"). None of the 5 too-strict cases were fixed. Results: `2026-12-05_dev_v3_claude-haiku-5-5.json`.
- **v4 (narrowed vagueness clause).** Against v2: false penalty 28.4% → 30.3% (CIs overlap), detection 90.9% → 97.0%. It fixed 11 of v2's failures (1 too strict, 2 too lenient, 8 bad-gold pairs) and added 9 new ones, all held-out. On reading, 6 of the 9 new ones are teacher texts that name no error ("misunderstood phrase", "missed a step in the calculation"), which the binary rule says are *different*, so v4 applies the rule v2 let slip. 1 is an annotation artefact, 1 has an artefact reference, and 1 is a real too-strict error (`x_79b43171f547_heldout0`). Grader errors on that reading: v2 8 (5 strict, 3 lenient), v4 6 (5 strict, 1 lenient). Results: `2026-12-05_dev_v4_claude-haiku-5-5.json`.

- **Reviewed references (D-14, 2026-12-06).** A blind review by `claude-opus-5-5` (`scripts/review_teacher_notes.py`, prompt `teacher_note_review/v1`) checked each teacher note on its own against the step and the reference solution: dev 93 valid / 36 invalid, test 104 / 29, $1.83. Removing invalid notes (held-out items whose explanation is one, invalid notes from every reference list, items left without references) keeps 122 of 175 dev items: 66 held-out, 56 other-drill. v4 on them: false penalty **12.1%** (8 of 66; CI 4.5–19.7), detection 96.4%. Results: `2026-12-06_dev_v4_claude-haiku-5-5_reviewed.json`.
  - The removed held-out items had failed 25 of 43 times in the raw run, the kept ones 8 of 66. That fits invalid notes being the cause. It is also what you'd see if Opus and Haiku tend to agree on what a note means: the review was blind to the grader's verdicts, but two LLMs' readings aren't independent. The reviewer has no gold of its own (D-8).
  - In the 10-note pilot, 1 verdict was borderline: "Not every class is three hours long" was judged a misdescription of a step that treats every class as 7 hours.
  - Raw and reviewed numbers are reported side by side. The ≤ 10% target applies to the reviewed number (D-15, 2026-12-06).

- **v6 (reference solution), not kept (2026-12-06).** Error analysis of v4's 8 reviewed failures: 4 terse texts judged too strictly, 3 reasoning slips (twice "90 situps is not in this problem", though 90 = 3 days × 30; once "6 burgers sold" judged different though it states the correct total), 1 cryptic note. v6 adds the reference solution to the input, one element. Reviewed false penalty 12.1% → 10.6% (8 → 7 of 66), detection 96.4% → 94.6%; raw unchanged at 30.3%. Changed verdicts: 1 fixed, 2 broken, all within the CIs. The situps items still fail with the same reason: the reference solution doesn't state 90, and the grader doesn't infer it. Config stays on v4. Results: `2026-12-06_dev_v6_claude-haiku-5-5{,_reviewed}.json`.

- **Reasoning effort (2026-12-06).** False penalty falls as effort rises, on raw and reviewed items alike (v6 reviewed: low 10.6%, medium 9.1%, high 4.5%). Both elements count: v4 · high reaches 9.1% reviewed, v6 · high 4.5%. Cost per 175-item run: $0.03 (v4 low) → $0.05 (v6 high).
  - **Leniency check.** Using the 28 held-out notes the blind review judged invalid (D-14) as a probe, v6 · high accepts 8 of them as *same* (29%) against 5 (18%) for v4 · low, while valid notes accepted go 88% → 96%. The gap between the two (about 70 points) barely changes, so most of the gain is the grader becoming more lenient overall, not better at telling them apart. Accepted examples that name almost no error: "Student has used the wrong number", "Used wrong units to work out the calculation". One more other-drill text gets through ("Used wrong week for basis of calculation"). The probe's labels come from an LLM reviewer, so it is indicative only.
  - Trade-off: on reviewed dev, tutors penalised for a correct explanation go from 8 to 3 of 66; vague explanations let through go up by about 3 of 28.

## feedback_generator

Two versions in `src/tutor_coach/components/feedback_generator.py`. Tutors see the LLM version (D-18) since 2026-12-06 (`prompts.feedback_generator` in config; user decision at 98.9% verdict consistency against the 100% target). The template is the baseline, and results stored from it still render in the app.

**LLM version (D-18).** One call per drill writes the whole text from the drill, the teachers' annotations, the tutor's answers and the graders' verdicts; the verdict fields of the output are copied by code. `claude-haiku-5-5`. Judges: `evals/feedback_judges.py` (verdict reader v3, faithfulness judge v1, both Haiku at high effort; calibration in `02_judge_calibration.md`). Results: `evals/results/feedback_generator/2026-12-06_dev_v*.json`.

| Version | Change | Verdict consistency (CI) | Faithfulness (CI) | Fully faithful | Median words | Kept? |
|---|---|---|---|---|---|---|
| template v1 | baseline, no LLM | 100% by construction | 100% by construction | 100% | — | baseline |
| v1 | task + inputs only | 69.5% (64.5–74.2) | 0.962 (0.954–0.969) | 74.2% | 143 | replaced |
| v2 | + one rule: assess only what the verdicts cover (no judgement of an ungraded explanation, no mention of an unscored reply) | 92.4% (89.5–95.0) | 0.964 (0.957–0.971) | 75.3% | 121 | **kept**: explanation mismatches 57 → 1 |
| v3 | + one rule: only a "No" rating is a reply failure (D-11) | 96.6% (94.7–98.2) | 0.958 (0.951–0.965) | 70.8% | 118 | **kept**: reply-dimension mismatches 48 → 5; explanation 1 → 9 |
| v4 | + one rule: *same* / *different* are graded verdicts, never "not graded" | 96.3% (94.5–97.9) | 0.964 (0.957–0.971) | 75.3% | 117 | **no**: explanation 9 → 5 but reply dimensions 5 → 11; no net gain |
| v3 · effort high | v3 with reasoning effort high instead of low | **98.9% (97.9–99.7)** | **0.972 (0.965–0.978)** | 82.1% | 101 | **yes, current** |

- **Inputs (n 380):** the 276 step / explanation cases of the template eval (73 dev drills × 3 tutor steps; explanations from the explanation grader's saved v6 · high dev outputs), plus 104 cases with a reply: the 8 replies of each of the 13 MRBench dialogues judged close to a drill, with MRBench's human labels as the ratings (no scorer rationale). States: step wrong 154, correct / same 105, correct / different 110, correct / not graded 11.
- **Cost:** about $0.40–0.43 per 380-feedback run, both judges included; no generation or judge errors.
- **v1's failures (116 of 380)** were two patterns: it judged explanations that weren't graded and commented on replies it never saw (explanation field 57, reply dimensions 116 mentions), and it treated "To some extent" as a failure. v2 and v3 add one rule for each.
- **Why not 100%.** The 4 remaining mismatches of v3 · high, read in full: 2 are the reader's errors (a text saying "No on all four dimensions" read as no criticism; a plain "graded as the same" read as unclear); 1 is the generator suggesting improvements on dimensions rated "To some extent"; 1 is borderline (advice to "give the student a concrete next step" read as a guidance failure). So the measured rate sits at about the reader's own error rate on generated prose, which the calibration can't see: on template text it recovered 120 of 120.
- **Why faithfulness isn't higher.** 76 unsupported claims in 2,675. Recurring: "No reply to the student was submitted or graded" (the sources don't say whether a reply was written; a side effect of v2's rule), general statements about what a rating means, and details of the problem restated slightly wrong.
- **What these numbers don't show:** whether the verdict is right (the graders' accuracy, inherited: DM-2, DM-3, DM-4), and whether the text helps a novice (unmeasured, D-18). On reading, v3 texts restate the ratings like a report ("was rated Yes on mistake identification, mistake location…"), which is consistent but stiff; nothing here measures that.
- **Limits:** 175 of the explanation cases come from the explanation-grader eval, so half of the *different* cases are notes about another drill's problem, which no tutor would write; the reply ratings are human labels without a rationale, while the app will pass the scorer's labels with one. v2–v4 were written from failures on these same dev items, so the gains are in-sample.

**Template v1 (baseline).** Template sentences filled from the drill and the graders' verdicts, plus verbatim quotes (teachers' step and descriptions, reference solution). Results: `evals/results/feedback_generator/2026-12-06_dev_template-v1.json` (re-run on the v6 · high grader outputs; the 2026-12-05 run used v4).

- **Inputs:** 73 dev drills × 3 tutor steps, 276 feedbacks, no LLM calls. States: correct/same 89, correct/different 86, correct/not graded (no descriptions) 7, wrong step 94.
- **How it's checked:** step numbers and teacher counts recomputed from `teacher_steps`; every quote must be verbatim in the drill or the tutor's explanation; the reference solution and answer must be verbatim; the stated verdicts must equal the graders' (fields and wording). A unit test confirms the checker fails on a wrong count, an altered quote and a flipped verdict.
- **Why 100%:** by construction. A template can only repeat its sources, so these are regression tests of the template code (D-9).
- **Rule (both versions):** the explanation is graded only when the tutor picked the teachers' step (`explanation_not_graded: step_wrong` in `data/taxonomy.yaml`).
- **Seen in the output:** every majority teacher's note is shown or passed to the generator, including inaccurate ones, and some reference solutions use another name than the problem (Sophia's drill says "Olivia"). Both come from StepVerify.

## reply_scorer

**Status: done on dev (2026-12-06).** v5 · Sonnet, effort low; clean set = blind review v2. **No test number:** the test run (review of test labels, then scoring) was skipped by the user on 2026-12-06, so the dev clean-set number is the final one and has been tuned on. The D-10 drill-framing check was skipped too, so accuracy in the app's drill framing is unmeasured.

**Reporting (D-17, from 2026-12-06):** binary only, "No" vs the rest: F1, precision and recall of "No", with debatable MRBench labels set aside; the raw number gets one line next to it. Weighted κ and 3-label macro-F1 in the rows below are kept as history.

LLM judge (`claude-sonnet-5-5` since 2026-12-06, prompt v5, effort low; iterated on `claude-haiku-5-5`), one call per reply, three labels per dimension. Gold: MRBench's single human label per reply (Q6). Context: the dialogue, as the annotators saw it. Results: `evals/results/reply_scorer/`.

| Version | Change | F1 of "No" (Ident / Loc / Guid / Act) | n | Kept? |
|---|---|---|---|---|
| v1 | Task + labels + dimension names | 0.615 (0.553–0.670) / 0.644 (0.601–0.688) / 0.526 (0.465–0.582) / 0.614 (0.565–0.663) | 848 | current; below target → error analysis |
| v1 · iteration subset | same, on the fixed 320-reply subset (baseline for v2+) | 0.617 (0.517–0.702) / 0.600 (0.523–0.669) / 0.531 (0.431–0.626) / 0.653 (0.571–0.725) | 320 | — |
| v2 | + label definitions per dimension (BEA 2025 shared task wording, paraphrased) | 0.672 (0.571–0.762) / 0.660 (0.581–0.729) / 0.545 (0.435–0.642) / 0.626 (0.530–0.716) | 320 | **kept**. Paired diff vs v1: +0.055 (−0.028–0.137) / **+0.060 (0.002–0.121)** / +0.015 (−0.062–0.089) / −0.027 (−0.121–0.067). Weighted κ up on all four (0.38→0.46, 0.40→0.44, 0.34→0.49, 0.41→0.62) |
| v3 | + one rule: a reply that gives the final answer or the corrected result is actionability "No" | 0.672 (0.571–0.763) / 0.654 (0.575–0.724) / 0.538 (0.435–0.639) / **0.712 (0.632–0.784)** | 320 | **kept** (borderline). Paired diff vs v2: actionability +0.086 (−0.006–0.181), others 0.000 / −0.006 / −0.008. Actionability "No" recall 0.47→0.64, precision 0.96→0.81; κ 0.62→0.64. Side effect: guidance "No" predicted 66→79 (support 66) |
| v4 | + reference solution in the input when one exists (29 of 40 subset dialogues, 232 of 320 replies) | 0.722 (0.627–0.803) / 0.664 (0.589–0.733) / 0.593 (0.496–0.683) / 0.709 (0.627–0.778) | 320 | **not kept**. Paired diff vs v3: +0.050 (−0.014–0.119) / +0.010 (−0.040–0.065) / +0.055 (−0.017–0.130) / −0.003 (−0.061–0.055), none significant. Gains are no larger on replies that got the reference (ident +0.055, guid +0.030, n 232) than on replies that didn't (+0.035, +0.099, n 88). So they can't be credited to the reference; run-to-run variation is about the size of the change |
| v5 | v3 + one rule: judge location and guidance against the student's actual first mistake (hints at the right step count, hints at a correct step or praise for a wrong correction don't) | 0.672 (0.576–0.760) / 0.683 (0.605–0.751) / 0.568 (0.470–0.659) / 0.723 (0.644–0.794) | 320 | **kept** after the noise check (see below). Paired diff vs v3: 0.000 / +0.030 (−0.032–0.093) / +0.030 (−0.036–0.096) / +0.011, none significant. Weighted κ location 0.46→0.53, guidance 0.48→0.55. Location false "No" 43→34 (missed unchanged at 29); guidance missed "No" 27→22 but false "No" 40→45. Fixes 10 of the 30 analysed cases, breaks none (in-sample, so expected) |
| v5 · high | same prompt, effort high instead of low | 0.617 (0.521–0.703) / **0.704 (0.633–0.766)** / 0.591 (0.503–0.675) / 0.659 (0.575–0.735) | 320 | **not kept**. Vs v5 · low: −0.054 / +0.021 / +0.023 / **−0.064 (−0.132 to −0.003)**. Stricter everywhere: false "No" up on all four (identification 28→40, location 34→52, guidance 45→58, actionability 14→23) while missed "No" falls on location (29→16) and guidance (22→14). Fixes the hints aimed at a correct step (#12, #14) and #23. Trades missed weaknesses for false ones, which D-11 counts as the worse error; cost ×1.9 ($0.20) |
| noise check | v3 and v5 each run a second time (`--repeat 1`, fresh samples, same prompt) | mean of 2 runs: v3 0.664 / 0.660 / 0.513 / 0.710; v5 0.662 / 0.678 / 0.560 / 0.728 | 320 × 2 | v5 − v3 on the means: −0.002 (−0.055–0.050) / +0.018 (−0.030–0.066) / +0.047 (−0.008–0.102) / +0.017 (−0.023–0.059). Both v5 runs beat both v3 runs on location, guidance and actionability; identification is tied. **v5 kept**: same cost, consistent direction, nothing worse |
| v5 · Sonnet | same prompt, `claude-sonnet-5-5` instead of Haiku (1 run) | **0.728 (0.646–0.802) / 0.739 (0.674–0.798)** / 0.667 (0.579–0.745) / **0.769 (0.704–0.829)** | 320 | **current** (switched 2026-12-06 by the user's decision; ×20 cost accepted). Vs the mean of 2 Haiku v5 runs: +0.066 (−0.008–0.148) / **+0.061 (0.006–0.120)** / **+0.106 (0.035–0.178)** / +0.041 (−0.014–0.099). Weighted κ 0.55 / 0.59 / 0.63 / 0.65. Gains come from recall (0.84–0.94); it says "No" more often than the annotators (99 vs 63 on identification, 133 vs 97 on location, 105 vs 66 on guidance, 117 vs 99 on actionability), so false "No" go up (identification 28→40, location 34→48, actionability 14→34) while missed "No" fall sharply (17→4, 29→12, 22→9, 35→16). Cost $1.84 per 320 replies, 20× Haiku |
| v6 · Sonnet | v5 + one rule: a reply that carries on an earlier, still-unresolved correction counts as identifying and locating the mistake; once fixed, moving on does not (1 run) | 0.727 (0.644–0.800) / 0.768 (0.705–0.828) / 0.663 (0.571–0.744) / 0.759 (0.689–0.821) | 320 | **not kept**. Paired diff vs v5 · Sonnet: −0.001 / +0.029 (−0.012–0.072) / −0.004 / −0.009, all inside the run-to-run noise (±0.05). On the 8 targeted replies, identification moved from "No" to "To some extent" in 5, but location stayed "No" in 4 (Ms Jones ×3, Maria). Cost $1.92 |
| v7 · Sonnet | v5 + one rule: beyond the cases already marked No, use No only when the reply offers nothing for the dimension; a partial or implicit attempt is To some extent (1 run; reported binary, D-17) | raw F1 0.710 / 0.752 / 0.691 / 0.770; precision 0.60 / 0.68 / 0.58 / 0.72, recall 0.87 / 0.85 / 0.85 / 0.83. Set-aside estimate (v5 sample rates) F1 0.811 / 0.843 / 0.798 / 0.855 | 320 | **not kept**. Paired vs v5 · Sonnet: precision +0.002 / +0.039 (−0.002–0.079) / +0.040 (0.000–0.083) / +0.010; recall −0.063 (−0.145–0.000) / −0.031 / −0.015 / −0.010; F1 −0.019 / +0.013 / +0.025 / +0.001. False "No" 170 → 148 across the four dimensions, missed "No" 41 → 50. A small precision gain on location and guidance, paid for in identification recall, all within single-run noise. Cost $1.87 |

- **"No":** precision 0.49 / 0.58 / 0.47 / 0.58, recall 0.82 / 0.73 / 0.60 / 0.66. It says "No" more often than the annotators (244 vs 146 on identification, 332 vs 261 on location), so false weaknesses would dominate.
- **Stricter than the annotators overall.** Most replies rated "Yes" by the human get "To some extent": 359 of 637 on identification, 358 of 472 on guidance, 306 of 488 on actionability. Of gold "No", it predicts "Yes" only 2–14 times per dimension.
- **By replier:** false "No" ratings are most frequent for Llama-3.1-8B (94 of 424) and the human expert (77); Phi3, whose replies are mostly generic praise, has the fewest (43). The expert's short Socratic questions ("So how many more calories does he get from catching squirrels?") seem to be credited by annotators and not by v1, to be checked in error analysis.
- **Cost:** $0.24 for 848 replies, no errors. From v2 on, versions are compared on the 320-reply iteration subset (paired bootstrap); the kept one is confirmed on all 848.
- **v2 (current, iteration subset):** much closer to the annotators. Predicted "No" now matches gold support on identification (62 vs 63), location (106 vs 97) and guidance (66 vs 66). The strictness on "Yes" is mostly gone: on actionability, gold "Yes" rated "Yes" went from 44 to 115 of 181. New weak spot: actionability "No" precision 0.96 but recall 0.47. 45 of 99 gold "No" are rated "To some extent", mostly replies that hand over the answer or only say "double-check", which v2's rationale itself calls of "limited" actionability. Not yet confirmed on all 848.
- **v3 (current):** actionability reaches the target on the point estimate (0.712), but its CI still dips below 0.7 and the paired gain over v2 just touches 0. It is kept because the gain is on the dimension it targets, and no dimension is significantly worse. Identification, location and guidance are unchanged from v2.
- **Clean set (D-17, blind review by `claude-opus-5-5`, 2026-12-06, $5.01).** Opus judged each MRBench label on the 320-reply subset *clear* or *debatable*, seeing the dialogue, the reference solution and the labels but never a scorer's output. It flagged 84 / 85 / 109 / 87 labels as debatable (26–34%), mostly gold "Yes" (68 / 56 / 57 / 45). Binary results on the clear labels (F1 / precision / recall of "No", binary κ):

  | Version | Identification | Location | Guidance | Actionability |
  |---|---|---|---|---|
  | Haiku v1 | 0.738 / 0.69 / 0.80, κ 0.64 | 0.760 / 0.71 / 0.81, κ 0.62 | 0.735 / 0.80 / 0.68, κ 0.66 | 0.667 / 0.69 / 0.65, κ 0.53 |
  | Haiku v3 (2 runs) | 0.792 / 0.91 / 0.70, κ 0.73 (both) | 0.803–0.824, κ 0.70–0.74 | 0.722–0.727, κ 0.64–0.66 | 0.874–0.879, κ 0.82–0.83 |
  | Haiku v5 (2 runs) | 0.821–0.829, κ 0.77–0.78 | 0.823–0.841, κ 0.73–0.76 | 0.772–0.812, κ 0.70–0.75 | 0.882–0.899, κ 0.83–0.86 |
  | Haiku v5 · high | 0.821, κ 0.77 | 0.869, κ 0.80 | 0.835, κ 0.77 | 0.824, κ 0.75 |
  | **Sonnet v5 (current)** | **0.934 / 0.92 / 0.95, κ 0.91 (0.85–0.97)** | **0.940 / 0.90 / 0.99, κ 0.91 (0.85–0.96)** | **0.964 / 0.93 / 1.00, κ 0.95 (0.90–0.99)** | **0.879 / 0.80 / 0.97, κ 0.82 (0.74–0.89)** |
  | Sonnet v6 | 0.926, κ 0.90 | 0.940, κ 0.91 | 0.963, κ 0.95 | 0.885, κ 0.83 |
  | Sonnet v7 | 0.908, κ 0.88 | 0.951, κ 0.92 | 0.964, κ 0.95 | 0.895, κ 0.84 |

  **Review v2 (stricter, 2026-12-06, $4.81): adopted as the clean set.** v2 says *debatable* only when another label is clearly more defensible. It flagged 26 / 33 / 40 / 28 labels (8–13%). On the v2 clear labels (F1 / precision / recall of "No", binary κ; disagreements set aside):

  | Version | Identification | Location | Guidance | Actionability | Set aside |
  |---|---|---|---|---|---|
  | Haiku v1 | 0.676 / 0.59 / 0.79, κ 0.57 | 0.673, κ 0.50 | 0.655, κ 0.56 | 0.667, κ 0.53 | 27% |
  | Haiku v3 (2 runs) | 0.718–0.737, κ 0.65–0.67 | 0.729–0.746, κ 0.60–0.63 | 0.610–0.639, κ 0.52–0.54 | 0.780–0.787, κ 0.70–0.71 | 32–34% |
  | Haiku v5 (2 runs) | 0.736–0.748, κ 0.66–0.68 | 0.746–0.770, κ 0.63–0.67 | 0.656–0.683, κ 0.56–0.59 | 0.800, κ 0.72 | 34–36% |
  | Haiku v5 · high | 0.719, κ 0.64 | 0.788, κ 0.68 | 0.713, κ 0.62 | 0.720, κ 0.61 | 37% |
  | **Sonnet v5 (current)** | **0.831 / 0.75 / 0.94, κ 0.78** | **0.838 / 0.75 / 0.95, κ 0.76** | **0.820 / 0.73 / 0.93, κ 0.76** | **0.833 / 0.75 / 0.94, κ 0.75** | 46% |
  | Sonnet v6 | 0.806, κ 0.75 | 0.854, κ 0.78 | 0.821, κ 0.77 | 0.833, κ 0.75 | 45% |
  | Sonnet v7 | 0.809, κ 0.75 | 0.849, κ 0.78 | 0.848, κ 0.80 | 0.836, κ 0.76 | 47% |

  v2 sets aside 46% of Sonnet's disagreements. That is close to the 43% from Claude's independent hand reading, and v2's clean F1 (0.83 / 0.84 / 0.82 / 0.83) matches the hand-reading estimate (0.83 / 0.83 / 0.78 / 0.85). Sonnet still loses a larger share to the review than Haiku v5 (36%), so some shared reading remains. The v1 review below (looser) is kept as history

  **v1 review circularity check.** The review set aside 81% of Sonnet v5's "No" disagreements (170 of 211), 65% of Haiku v5's (145 of 224) and 49% of Haiku v1's (144 of 291). Claude's hand reading of a Sonnet sample put the debatable share at about 43%. The reviewer and the scorer are both Claude models and read replies alike, so "clean" partly means "labels Claude agrees with". The clean number is an upper bound and the raw number a lower bound. Both are reported, as D-15 does for the explanation grader. The ranking holds on the clean set too: Sonnet > Haiku v5 > v3 > v1, and v6/v7 are no better than v5
- **Run-to-run noise** (2026-12-06, same prompt run twice on the subset). F1 of "No" moves by 0.003–0.049 per dimension between identical runs: v3 guidance 0.538 vs 0.489. The two runs give the same label on only 79–85% of replies, and 11–33 of 320 replies switch between "No" and not-"No". So a single-run difference under about 0.05 says nothing. The v3 keep (+0.086 on actionability) is above that, and the v4 "gains" (+0.05) are not. From now on, versions are compared on the mean of 2 runs. The final test number should be reported the same way. For DM-6 this means a tutor's profile can differ between two scorings of the same replies; the aggregator's k ≥ 3 rule over 20 replies has to absorb it.
- **"To some extent" counted as "Yes"** (requested 2026-12-06; binary No vs Yes, iteration subset). F1 of "No" doesn't change by construction: it already scores "No" against everything else. What changes is the reported agreement:

  | Version | Accuracy (majority) Ident / Loc / Guid / Act | Cohen's κ | Macro-F1 |
  |---|---|---|---|
  | v1 | 0.806 (0.803) / 0.713 (0.697) / 0.784 (0.794) / 0.787 (0.691) | 0.50 / 0.38 / 0.39 / 0.50 | 0.74 / 0.69 / 0.70 / 0.75 |
  | v2 | 0.872 / 0.784 / 0.812 / 0.828 | 0.59 / 0.50 / 0.43 / 0.53 | 0.80 / 0.75 / 0.71 / 0.76 |
  | v3 | 0.872 / 0.775 / 0.791 / 0.841 | 0.59 (0.47–0.70) / 0.49 (0.38–0.59) / 0.40 (0.28–0.53) / 0.60 (0.51–0.70) | 0.80 / 0.74 / 0.70 / 0.80 |
  | v5 · Haiku (mean of 2 runs) | 0.853 / 0.799 / 0.789 / 0.847 | 0.57 / 0.53 / 0.43 / 0.63 | 0.78 / 0.77 / 0.71 / 0.81 |
  | v5 · Sonnet (current, 1 run) | 0.863 / 0.812 / 0.822 / 0.844 | 0.64 (0.54–0.73) / 0.60 (0.51–0.68) / 0.55 (0.45–0.65) / 0.65 (0.56–0.74) | 0.82 / 0.80 / 0.77 / 0.83 |

  Binary macro-F1 is ≥ 0.70 on all four for v3, but it averages in the F1 of "Yes", the majority class (69–80% of replies). For v3, guidance accuracy (0.791) is below always saying "Yes" (0.794); v5 · Sonnet is the first version to beat that baseline on guidance (0.822). The binary view looks better than the scorer is at finding weaknesses, which is why D-16 keeps F1 of "No" as the target.
- **Why not higher** (error analysis of 30 failures, `03_error_analysis.md`): `gold_ambiguous` 11, `prompt_instruction` 9, `context_missing` 8, `taxonomy_overlap` 2. What these mean: off-topic Phi3 replies get guidance "To some extent" from the annotators, and replies with wrong math are rated "Yes". The prompt never defines the dimensions, so hints and Socratic questions go uncredited and revealed answers aren't marked unactionable. v1 solves the problem itself and sometimes gets it wrong (Brinley 465, Lilibeth 1200). v2 adds the shared task's label definitions; the reference solution is next in line.

## profile_aggregator

Deterministic (`src/tutor_coach/components/profile_aggregator.py`). Per weakness: occurrences / opportunities (drills where it applies); reported when it occurs in ≥ 3 drills and its rate is above the tutor's overall error rate by more than `margin` (config `profile`). Evidence comes from the feedback output: *misses_mistake* = step wrong (every drill), *misexplains_mistake* = explanation *different* (only drills where it was graded), and since S2 one reply weakness per MRBench dimension, shown when the reply scorer rates it "No" (D-11).

**DM-6 on dev (2026-12-06)** (`evals/profile_aggregator.py`, result `evals/results/profile_aggregator/2026-12-06_dev_v5_claude-sonnet-5-5.json`, $2.77). MRBench's 8 repliers as tutors, 40 disjoint 20-reply assessments. Each assessment gets two profiles from the same rule: one from the human labels (gold), one from the reply scorer's labels (v5 · Sonnet, dialogue context). Reply weaknesses only: MRBench has no diagnosis answers. No scorer errors.

  | margin | top-1 @5 | @10 | @15 | @20 | false-weakness @20 |
  |---|---|---|---|---|---|
  | 0 | 0.775 | 0.600 | 0.525 | 0.550 | 0.338 |
  | 0.05 | 0.825 | 0.625 | 0.500 | 0.475 | 0.462 |
  | 0.10 | 0.800 | 0.625 | 0.625 | 0.600 | 0.560 |
  | 0.15 | 0.875 | 0.750 | 0.750 | 0.750 | 0.667 |
  | **0.20 (chosen)** | 0.950 | 0.825 | 0.800 | **0.875** (0.775–0.975) | **0.625** (0.25–1.0) |

- **Margin 0.20 chosen by the protocol's rule** (top-1 at 20 replies), now in config. Gold top weakness at 0.20: "none" 37, *not_actionable* 3. Predicted: "none" 32, *not_actionable* 6, *no_mistake_location* 1, *no_guidance* 1. Top-1 per tutor: 0.6 (Llama 3.1 405B) to 1.0.
- **Top-1 meets 80% but doesn't beat always saying "none" (0.925).** The margin applies to both profiles, so a larger margin also turns the gold profiles into "none" and makes the task easier. Tuning margin by top-1 drifts toward that. This is a flaw in the protocol fixed before the run (`03_data_mining_goals.md`), recorded rather than changed after seeing the numbers.
- **False-weakness rate 62.5% (5 of 8), target ≤ 20%: not met.** All 5 have the same cause (`03_error_analysis.md`): on those tutors the scorer marks about twice as many "No" as the annotators (e.g. Expert_2 location 50% vs 15%; Llama 405B_0 actionability 40% vs 10%), so the weakness clears the margin the gold rate doesn't. It's the scorer's precision of "No" (0.73–0.75 on the clean set, about 0.6 raw), amplified by aggregation. Only 8 weaknesses were reported, so the CI is very wide.
- **Limits.** MRBench's repliers are an expert and LLMs, not novices: few of them have a dominant reply weakness, so top-1 is dominated by "none". The gold uses raw human labels, debatable ones included. No test run (skipped by the user).
- **Diagnosis family:** no tutor with a known diagnosis profile exists; still covered by unit tests only. Known risk: *misexplains_mistake* is driven by the explanation grader (false penalty 21% raw, 4.5% reviewed, v6 · high, dev).
