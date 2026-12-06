# Judge calibration

LLM judges and how far their verdicts can be trusted (`judge-calibration` skill). Iteration history per judge: `evals/results/<judge>/calibration_log.md`.

## explanation_grader

Current (since 2026-12-06): prompt `explanation_grader/v6` (v4 + the reference solution), `claude-haiku-5-5`, reasoning effort high. Before: v4 at low effort. Reference from StepVerify teachers' descriptions (D-8), dev: 109 held-out descriptions (should be *same*), 66 descriptions of another drill's mistake with the same error category (should be *different*).

| | Grader: same | Grader: different |
|---|---|---|
| Reference: same (held-out) | 76 | 33 |
| Reference: different (other drill) | 2 | 64 |

- **False penalty** 30.3% (CI 22.0–38.5), target ≤ 10%: **not met**. **Detection** 97.0% (CI 92.4–100), target ≥ 80%: met. No κ: the reference comes from how items are built, not from a human verdict per item, and the two rates fix the matrix.
- **Spread:** 44.6% of all verdicts are *same*; on held-out 70% *same*, on other-drill 97% *different*. The grader separates the two kinds; it isn't stuck on one label.
- **Rubric:** label definitions in the prompt (from v3; v4 narrowed the vagueness clause; v6 adds the reference solution to the input). Anchor examples were tried (v5, from the few-shot split) and not kept: they lowered false penalty by making the grader accept notes that name no error, against the binary rule.
- **Model:** Sonnet and Opus with the same prompt land within Haiku's CIs (27.5% / 28.4% false penalty, 98.5% detection) and agree with it on 165–166 of 175 items; Haiku is kept at 1/18–1/33 of the cost.
- **Bias checks** (10 items): reversing the teachers' notes, padding the explanation, or wrapping it in polite hedging each flipped 1 verdict, always the same borderline item. No systematic order, length or tone bias seen; verdicts on borderline notes are unstable.
- **Interpretation:** usable for the profile's *misexplains_mistake* with a caveat. About a quarter of held-out pairs aren't valid "same" pairs (`03_error_analysis.md`), so measured false penalty overstates real errors; on the pairs not tagged as bad, v4 marks down 13 of 83, and 6 of those are notes that name no error. The S2 review of the references decides how this is reported (`04_project_plan.md`).

## reply_scorer

Slice S2: weighted κ against MRBench's labels per dimension (DM-4).

## Update 2026-12-06: v6 at high effort

- **Reviewed references (D-14):** false penalty 4.5% (3 of 66, CI 0–10.6), detection 94.6% (n 56). Raw: 21.1% / 95.5%. Against v4 at low effort on raw items: 11 verdicts fixed, 2 broken (sign test p ≈ 0.02).
- **Leniency:** of the 28 dev notes the blind review judged invalid, v6 · high accepts 8 (29%) against 5 (18%) for v4 · low; valid notes accepted go 88% → 96%. The gain is mostly a shift toward *same*, not sharper separation. The probe's labels come from an LLM, so it is indicative.
- **Bias checks** (10 items, `2026-12-06_dev_bias_v6_claude-haiku-5-5.json`, effort high from config): order 0 flips, length 0, tone 0 (v4: 1 / 1 / 1).
- **Interpretation:** usable for *misexplains_mistake*. Fewer good tutors get a false weakness; somewhat more vague explanations pass as correct. Confirmed or not by the test run.

## feedback judges (DM-5, D-18)

Two judges score the generated feedback (`evals/feedback_judges.py`); both `claude-haiku-5-5` at high effort. Neither has a human reference in the datasets, so they are calibrated on texts whose content is known by construction (D-8): 120 dev template-v1 feedbacks spread over all states (plus one template sentence per reply dimension rated "No"), and 120 copies with one injected error. Run: `uv run python -m evals.feedback_judges_calibration --n 120`. Log: `evals/results/feedback_generator/calibration_log.md`.

**Verdict reader** (`feedback_verdict_reader/v3`): sees only the text; states the step verdict, the explanation verdict and which reply dimensions are criticised.

| Version | Change | Stated verdicts recovered | Kept? |
|---|---|---|---|
| v1 | task + labels | 115 of 120 (95.8%, CI 92.5–99.2) | replaced |
| v2 | + rule: reply dimensions are about the reply only | 118 of 120 (98.3%, CI 95.8–100) | kept: the reply-dimension misreadings are gone (6 fields → 0) |
| v3 | + rule: report what the text says, don't re-grade | 120 of 120 | **current** (acceptance ≥ 95%) |

**Faithfulness judge** (`feedback_faithfulness_judge/v1`): lists the text's claims and marks each supported / unsupported by the generator's sources.

| Setting | Clean texts flagged | Claims on clean texts marked supported | Texts with an injected error flagged | Accepted? |
|---|---|---|---|---|
| v1 · effort low (n 60) | 61.7% | 91.6% of 730 | 60 of 60 | no (acceptance: ≤ 10% clean flagged, ≥ 90% injected flagged) |
| v1 · effort high (n 120) | 3.3% (4 of 120; CI 0.8–6.7) | — | 120 of 120: teacher count 33, answer 23, teachers' step 20, invented claim 20, other drill's note 17, flipped verdict 7 | **yes, current** |

- At low effort the judge marked about 1 in 12 true claims unsupported ("Right step" against a verdict of *correct*; teacher counts that are in the sources), so a fully faithful text would have scored about 0.92. Only the effort changed between the two rows.
- **Limits.** Template text is easier to read than generated prose: on the generated dev feedbacks the reader misread at least 2 of 380 (see `01_eval_summary.md`). The injected errors are blunt (a changed number, a foreign note); a subtle misstatement of the problem is not covered. Reader v2 and v3 were written from misses on these same texts. The acceptance thresholds were set by the developer before the runs, not derived from data. Bias checks (order, length, tone) were not run for these judges.
- Not human agreement: no person labelled anything (D-8).

