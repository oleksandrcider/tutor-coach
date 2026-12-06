---
name: judge-calibration
description: Use when building or changing any LLM-as-judge in tutor-coach (explanation grader, reply scorer, feedback faithfulness/helpfulness judge), when a judge's rubric or prompt changes, or when someone asks whether the judge's scores can be trusted.
---

# Judge calibration

An LLM judge is a component too, and it needs its own evaluation. The goal: show that the judge tells high from low quality the way the datasets' human annotators would. There is no hand labelling in this project (D-8): every reference comes from dataset annotations.

## Procedure

1. **Rubric first.** `prompts/<judge>/vN.md` must define every score level with a concrete anchor example taken from the data (one clearly good, one borderline, one clearly bad). Vague levels ("good", "ok") are not allowed.
2. **Human reference.**
   - Reply scorer: MRBench human labels are the reference — use dev items only.
   - Explanation grader: StepVerify teachers' descriptions. Positives: one majority teacher's description held out and graded against the other majority teachers' descriptions (should not be "different"). Negatives: a description of another drill's mistake with the same error category (should be "different"). Dev drills only.
   - Any other judge: find a reference in the dataset annotations; if none exists, prefer a deterministic check or template over an unverifiable judge, and say so.
3. **Run** the judge on the reference items. Compute:
   - agreement, by judge:
     - reply scorer: per dimension, F1 of "No" with its precision and recall (the target, D-16), binary only and with debatable labels set aside (D-17), against MRBench's label for the same reply — model vs human on identical items
     - explanation grader: false penalty and detection with 95% CIs. No κ: there is no second annotator and no per-item human verdict (the reference comes from how each item is built), and with two classes these two rates plus the item counts already fix the whole confusion matrix, while κ would shift with the held-out : other-drill mix chosen in data preparation
   - confusion matrix — where exactly does it disagree?
   - score spread — the distribution of scores; a judge that clusters everything at 4/5 is useless
   - bias checks on 10 items: answer-order swap, adding length without content, removing politeness. Scores should not move.
4. **Interpret** against the component's targets in `03_data_mining_goals.md` (explanation grader: false penalty ≤ 10% on reviewed references, detection ≥ 80%; reply scorer: F1 of "No" ≥ 0.7 on each dimension). κ, where reported (reply scorer): < 0.4 weak; 0.4–0.6 moderate; > 0.6 good.
5. **Iterate** on dev only: change the rubric/anchors, rerun, log each version's agreement metrics in `evals/results/<judge>/calibration_log.md` (version, metrics, what changed, why).
6. Add the final agreement metrics and confusion matrix to `docs/05_evaluation/02_judge_calibration.md`.

## Rules
- Never calibrate a judge against another LLM's labels and call it human agreement.
- Never ask the user to label items (D-8).
