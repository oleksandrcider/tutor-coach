---
name: judge-calibration
description: Use when building or changing any LLM-as-judge in tutor-coach (decision grader, reply scorer, feedback faithfulness/helpfulness judge), when a judge's rubric or prompt changes, or when someone asks whether the judge's scores can be trusted.
---

# Judge calibration

An LLM judge is a component too, and it needs its own evaluation. The goal: show that the judge tells high from low quality the way a human (or MRBench annotator) would.

## Procedure

1. **Rubric first.** `prompts/<judge>/vN.md` must define every score level with a concrete anchor example taken from the data (one clearly good, one borderline, one clearly bad). Vague levels ("good", "ok") are not allowed.
2. **Human reference.**
   - Reply scorer: MRBench human labels are the reference — use dev items only.
   - Decision grader / feedback judge: the human-labelled sample in `evals/human/<judge>.jsonl` (≥30 items, labelled by the user, not by an LLM). If it's empty, stop and ask the user to label it; give them a short labelling guide.
3. **Run** the judge on the reference items. Compute:
   - agreement: accuracy, Cohen's κ (weighted κ for ordinal scales)
   - confusion matrix — where exactly does it disagree?
   - score spread — the distribution of scores; a judge that clusters everything at 4/5 is useless
   - bias checks on 10 items: answer-order swap, adding length without content, removing politeness. Scores should not move.
4. **Interpret** κ: < 0.4 weak → don't use for reporting; 0.4–0.6 moderate → report with caveat; > 0.6 good.
5. **Iterate** on dev only: change the rubric/anchors, rerun, log each version's κ in `evals/results/<judge>/calibration_log.md` (version, κ, what changed, why).
6. Add the final κ and confusion matrix to `docs/05_evaluation/02_judge_calibration.md`.

## Rules
- The judge model must not be the same model that generated the simulated tutor answers it scores (see `simulate-tutors`).
- Never calibrate a judge against another LLM's labels and call it human agreement.
