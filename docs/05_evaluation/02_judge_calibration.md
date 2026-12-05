# Judge calibration

LLM judges and how far their verdicts can be trusted (`judge-calibration` skill). Iteration history per judge: `evals/results/<judge>/calibration_log.md`.

## explanation_grader

Current: prompt `explanation_grader/v4`, `claude-haiku-5-5`. Reference from StepVerify teachers' descriptions (D-8), dev: 109 held-out descriptions (should be *same*), 66 descriptions of another drill's mistake with the same error category (should be *different*).

| | Grader: same | Grader: different |
|---|---|---|
| Reference: same (held-out) | 76 | 33 |
| Reference: different (other drill) | 2 | 64 |

- **False penalty** 30.3% (CI 22.0–38.5), target ≤ 10%: **not met**. **Detection** 97.0% (CI 92.4–100), target ≥ 80%: met. No κ: the reference comes from how items are built, not from a human verdict per item, and the two rates fix the matrix.
- **Spread:** 44.6% of all verdicts are *same*; on held-out 70% *same*, on other-drill 97% *different*. The grader separates the two kinds; it isn't stuck on one label.
- **Rubric:** label definitions in the prompt (v4). Anchor examples were tried (v5, from the few-shot split) and not kept: they lowered false penalty by making the grader accept notes that name no error, against the binary rule.
- **Model:** Sonnet and Opus with the same prompt land within Haiku's CIs (27.5% / 28.4% false penalty, 98.5% detection) and agree with it on 165–166 of 175 items; Haiku is kept at 1/18–1/33 of the cost.
- **Bias checks** (10 items): reversing the teachers' notes, padding the explanation, or wrapping it in polite hedging each flipped 1 verdict, always the same borderline item. No systematic order, length or tone bias seen; verdicts on borderline notes are unstable.
- **Interpretation:** usable for the profile's *misexplains_mistake* with a caveat. About a quarter of held-out pairs aren't valid "same" pairs (`03_error_analysis.md`), so measured false penalty overstates real errors; on the pairs not tagged as bad, v4 marks down 13 of 83, and 6 of those are notes that name no error. The S2 review of the references decides how this is reported (`04_project_plan.md`).

## reply_scorer

Slice S2: weighted κ against MRBench's labels per dimension (DM-4).
