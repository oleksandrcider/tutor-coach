# Evaluation summary

One row per component metric (`component-eval` skill). Results files: `evals/results/<component>/`. Dev numbers while iterating; test numbers only from final runs.

| Component | Metric | Score | Baseline | Target | n | Split | Verdict |
|---|---|---|---|---|---|---|---|
| drill_selector | Coverage: every position ≥ 3 and ≥ 3 gradable drills | 100% | 83.4% (random 20) | 100% (DM-1) | 500 assessments | dev | met |
| drill_selector | Gradable (described) share | 100% | 90.6% | — | 500 | dev | — |
| drill_selector | Max position-share deviation from pool | 1.9 pts | 10.1 pts | — | 500 | dev | — |
| step_grader | Verdicts consistent with the D-6 key | 100% | — | 100% (correct by construction) | 208 teacher answers | dev | met |
| step_grader | Real teachers' steps marked correct | 87.5% (CI 82.7–91.8) | naive tutors 12–23% | — (reported, D-6) | 208 | dev | — |
| explanation_grader | False penalty (held-out teacher judged *different*) | 30.3% (CI 22.0–38.5), v4 | word overlap 34.9%; always-same 0% | ≤ 10% | 109 | dev | **not met** (gold-limited, see below) |
| explanation_grader | Detection (other drill's text judged *different*) | 97.0% (CI 92.4–100), v4 | word overlap 78.8%; always-same 0% | ≥ 80% (proposed) | 66 | dev | met |
| feedback_generator | Faithfulness (claims matching the drill, recomputed) | 100% (1,798 claims) | the template is the DM-5 fixed-template baseline | ≥ 0.90 | 276 | dev | by construction: a template only copies its sources, so this is a regression check, not a quality measure |
| feedback_generator | Verdict consistency with the graders | 100% | — | 100% | 276 | dev | by construction (as above). Whether the verdict shown is right is the graders' accuracy: 33 of 109 feedbacks on held-out teacher notes say "doesn't name the mistake" (explanation grader false penalty) |
| profile_aggregator | Top-1 agreement, false-weakness rate (DM-6) | not measured yet | always the most common weakness | ≥ 80%; ≤ 20% | — | — | **no eval yet**: needs tutors with known profiles, which S2 gets from MRBench's repliers; S1 has unit tests only |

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

LLM judge (`claude-haiku-5-5`, prompt v4), binary verdict same / different (a vague explanation counts as *different*). Gold from teachers' annotations (D-8): `data/processed/explanation_refs_dev.jsonl`. Results: `evals/results/explanation_grader/`.

| Version | Change | False penalty (CI) | Detection (CI) | n | Kept? |
|---|---|---|---|---|---|
| v1 | Task + 3 labels (same / partly / different) | 0/5 | 5/5 | 10 (pilot) | replaced: "partly" can't be checked against the gold (back-loop 2026-12-05) |
| v2 | Same text, binary labels | 28.4% (20.2–36.7) | 90.9% (83.3–97.0) | 175 | replaced by v4 |
| v3 | v2 + label definitions (what counts as same / different) | 34.9% (26.6–44.0) | 98.5% (95.5–100) | 175 | **no**: false penalty worse; config stays on v2 |
| v4 | v3 with the vagueness clause narrowed: a short text is *same* if, read with the step, it can only mean the teachers' error; *different* only if it names no error | 30.3% (22.0–38.5) | 97.0% (92.4–100) | 175 | **yes**, current: detection up beyond v2's CI; false penalty within v2's CI, and 6 of its 9 new failures are notes that name no error (the binary rule's *different*) |
| v5 | v4 + 3 anchor examples from the few-shot split | 24.8% (17.4–33.0) | 93.9% (87.9–98.5) | 175 | no: the drop in false penalty comes from accepting 4 notes that name no error; other-drill texts accepted 2 → 4 |
| v4 · Sonnet | model comparison | 27.5% (19.3–35.8) | 98.5% (95.5–100) | 175 | no: within Haiku's CIs, $0.51 vs $0.03 |
| v4 · Opus | model comparison | 28.4% (20.2–37.6) | 98.5% (95.5–100) | 175 | no: within Haiku's CIs, $0.94 vs $0.03 |

- **Verdicts:** held-out 78 same / 31 different; other-drill 60 different / 6 same. No errors; $0.028 for the run.
- **Why false penalty is high:** 29 of the 37 failures trace to the gold, not the grader (`03_error_analysis.md`). Teacher descriptions are often vague ("misunderstood phrase"), describe a different aspect of the step than the other teacher, or contain no mistake at all, so "two majority teachers describe the same mistake" fails for about a quarter of held-out pairs. The grader's own errors are 5 too strict and 3 too lenient.
- **What this means:** against this gold, even a perfect grader would score about 24% false penalty, so the ≤ 10% target can't be shown with these references. Shorter-text filters don't change the rate (25% at every cut-off); pairs whose teachers share an error category score 22% vs 36%.
- **v3 (label definitions), not kept.** Detection rose 90.9% → 98.5% (2 of 3 too-lenient cases and all 3 generic-fit cases now *different*), but false penalty rose 28.4% → 34.9%. On the 83 held-out pairs not tagged as bad gold it went 5 → 18 penalised. The "too vague to tell which error is meant" clause made the grader reject short but correct texts ("Not all costs were included", "weight of the box", "Added an extra amount on"). None of the 5 too-strict cases were fixed. Results: `2026-12-05_dev_v3_claude-haiku-5-5.json`.
- **v4 (narrowed vagueness clause).** Against v2: false penalty 28.4% → 30.3% (CIs overlap), detection 90.9% → 97.0%. It fixed 11 of v2's failures (1 too strict, 2 too lenient, 8 bad-gold pairs) and added 9 new ones, all held-out. On reading, 6 of the 9 new ones are teacher texts that name no error ("misunderstood phrase", "missed a step in the calculation"), which the binary rule says are *different*, so v4 applies the rule v2 let slip. 1 is an annotation artefact, 1 has an artefact reference, and 1 is a real too-strict error (`x_79b43171f547_heldout0`). Grader errors on that reading: v2 8 (5 strict, 3 lenient), v4 6 (5 strict, 1 lenient). Results: `2026-12-05_dev_v4_claude-haiku-5-5.json`.

## feedback_generator

v1 is a fixed template (no LLM): template sentences filled from the drill and the graders' verdicts, plus verbatim quotes (teachers' step and descriptions, reference solution). AGENTS.md says start with the simplest thing; it meets both DM-5 targets, so no LLM version is built. Results: `evals/results/feedback_generator/2026-12-05_dev_template-v1.json`.

- **Inputs:** 73 dev drills × 3 tutor steps (the teachers' step, a minority teacher's step when there is one, the nearest step no teacher chose). For the teachers' step, the explanation grader's saved v4 dev outputs are used (held-out and other-drill descriptions), so 276 feedbacks and no new LLM calls. States: correct/same 78, correct/different 97, correct/not graded (no descriptions) 7, wrong step 94.
- **How it's checked:** step numbers and teacher counts recomputed from `teacher_steps`; every quote must be verbatim in the drill or the tutor's explanation; the reference solution and answer must be verbatim; the stated verdicts must equal the graders' (fields and wording). A unit test confirms the checker fails on a wrong count, an altered quote and a flipped verdict.
- **Why 100%, and what it doesn't show:** by construction. A template can only repeat its sources, so these checks are regression tests of the template code, not an evaluation of the feedback. Two things that matter are not measured here: whether the verdict shown is right (that is the step and explanation graders' accuracy, inherited one to one), and whether the feedback helps a novice improve (no dataset label covers it).
- **Rule added:** the explanation is graded only when the tutor picked the teachers' step; otherwise it explains another step and the feedback says so (`explanation_not_graded: step_wrong` in `data/taxonomy.yaml`).
- **Seen in the output:** the feedback shows every majority teacher's note, including inaccurate ones (e.g. "used the brother's score…" on the Levi drill), and some reference solutions use another name than the problem (Sophia's drill: the reference solution says "Olivia"). Both come from StepVerify; the S2 label review covers the first.

## profile_aggregator

Deterministic (`src/tutor_coach/components/profile_aggregator.py`). Per weakness: occurrences / opportunities (drills where it applies); reported when it occurs in ≥ 3 drills and its rate is above the tutor's overall error rate by more than `margin` (config `profile`, starts at 0). Diagnosis evidence comes from the feedback output: *misses_mistake* = step wrong (every drill), *misexplains_mistake* = explanation *different* (only drills where it was graded, i.e. the step was right and the teachers described the mistake).

- **Not evaluated yet.** StepVerify has no annotator ids, so its teachers can't stand in for tutors, and there are no simulated tutors. Per the project plan, S1 checks the aggregator with unit tests (10 cases: k rule, rate above overall, ranking, margin, "none", empty profile, evidence from feedback). Top-1 agreement and false-weakness rate are measured in S2 on MRBench's 8 repliers (DM-6), where `margin` is also tuned on dev.
- **Known risk carried into S2:** *misexplains_mistake* is driven by the explanation grader, whose false penalty is 30% against the current references (6–16% on pairs not tagged as bad). A tutor who explains well could still reach 3 *different* verdicts in 20 drills and get a false weakness; DM-6's false-weakness rate is where this shows.
- **Calibration** (`02_judge_calibration.md`, log in `evals/results/explanation_grader/calibration_log.md`): confusion matrix, spread, bias checks (order / length / tone: 1 flip each, all on one borderline item), model comparison. All three models land near 28–30% false penalty, so the gap is in the reference, not the model.
