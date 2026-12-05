# Error analysis

### explanation_grader — 2026-12-05
- Metric: false penalty 28.4% (n=109, CI 20.2–36.7) on v2 (Haiku); detection 90.9% (n=66, CI 83.3–97.0). Target false penalty ≤ 10%.
- Top causes (all 37 failures read; tags are the developer's reading, not gold):
  - held-out (31): vague teacher text, judged *different* as the binary rule says: 12 · teachers describe different mistakes or aspects: 8 · reference contains no mistake (terse or restated problem): 4 · text is not an explanation (annotation artefact): 2 · grader too strict (same mistake, other angle): 5
  - other-drill (6): another drill's generic text genuinely fits: 3 · grader too lenient: 3
  - gold-related 29, grader 8
- Examples: `x_0d8ee82e2a48_heldout2` (Levi: "used the brother's score instead of Levi's score" describes the error in step 3, 17 − 15, not the marked step 1 where the brother's final score 15 is needed; the grader's *different* is right); `x_cb3ade818942_heldout2` ("misunderstood phrase" — vague); `x_79b43171f547_heldout1` ("should be 90-(5×3)" vs "Not all costs were included" — grader too strict)
- Checks without new LLM calls: minimum-length filters leave false penalty at 24–26%; pairs whose teachers share an error category 22% (n=59) vs 36% (n=50)
- Change: none yet. The biggest bucket is the gold (a data-preparation issue), and no deterministic rule on the annotations separates the bad pairs
- Remaining gap explanation: about a quarter of held-out pairs aren't valid "same mistake" pairs, which caps measurable false penalty near 24% regardless of the grader

### explanation_grader — 2026-12-05 (v3)
- Metric: false penalty 28.4% → 34.9% (n=109, CI 26.6–44.0); detection 90.9% → 98.5% (n=66, CI 95.5–100)
- Targeted causes: grader too strict (5) and too lenient (3) from the v2 analysis
- Change: label definitions added (prompt v2 → v3): same = same wrong quantity/operation/relationship/misreading as at least one teacher, any wording or angle; different = another error, wrong direction, quantities not in this problem, or too vague
- Outcome: not kept. Too-strict cases: 0 of 5 fixed. Too-lenient: 2 of 3 fixed. 13 new failures, all held-out: 12 rationales cite vagueness, mostly about short texts that do point at the error when read against the step (`x_62b9804b6c8f_heldout1` "Added an extra amount on"; `x_79b43171f547_heldout0` "Not all cots were included"; `x_ff4f791e45f9_heldout1` "weight of the box"). The direction clause misfired once (`x_e15cade364cb_heldout0`)
- Remaining gap explanation: the vagueness criterion is the lever. Read literally it rejects terse tutor text, which is how teachers (and likely novice tutors) write

### explanation_grader — 2026-12-05 (v4)
- Metric: false penalty 28.4% (v2) → 30.3% (n=109, CI 22.0–38.5); detection 90.9% → 97.0% (n=66, CI 92.4–100)
- Targeted cause: v3's vagueness clause rejecting short but specific texts (12 of v3's 13 new failures)
- Change: one clause (prompt v3 → v4). Short text is *same* if, read with the first wrong step, it can only mean the teachers' error; *different* only when it names no error
- Outcome vs v3: false penalty 34.9% → 30.3%, detection 98.5% → 97.0%. Vs v2: 11 failures fixed (strict 1, lenient 2, generic-fit 2, teachers-disagree 3, reference-has-no-mistake 3), 9 new (no error named 6, annotation artefact 2, too strict 1: `x_79b43171f547_heldout0` "Not all cots were included")
- Remaining gap explanation: the 12 vague held-out texts tagged in v2 and the 6 new ones are *different* by the rule and *same* by the gold. The gold can't express "this teacher's note is too vague", so false penalty stays near 30% whatever the grader does

### explanation_grader — "teachers describe different mistakes" re-read (2026-12-05)
Each of the 8 items (6 drills) checked against the problem and StepVerify's reference solution. In every drill one majority teacher's note is inaccurate for the marked step, in one of two ways:
- **Names a different or wrong error (3 drills, 4 items).** Levi `d_0d8ee82e2a48`: "used the brother's score instead of Levi's" is the step-3 error. Nigel `d_c4c83dde07dd`: "equation written for amount Mother gave … incorrect", but the left side (125 − x) is right and the right side 2(45 − x) + 10 is wrong. See-saw `d_2b44c9bb0019`: "trying to eliminate weight from both sides" doesn't describe the student's 60 + 40. Here the grader's *different* is correct when the bad note is the explanation, and wrong only because the bad note is the sole reference when the good one is held out (`x_2b44c9bb0019_heldout0`).
- **Right idea, wrong word (3 drills, 4 items).** TV show `d_7a48eba2fe0c`: "missed one episode" for one season. Austin `d_d5a38fbd9bb6`: "Austin will take longer than 60 seconds", probably meant Jake. Muffaletta `d_74e258489c1c`: "10 pounds of cheese and meat per sandwich" for 10 pounds of each in all. A strict grader says *different*, a charitable one *same*; which is right is a product choice about tutors' slips.
- Both kinds hit drills with only 2 majority notes, where the held-out note's single reference can be the bad one. In the product a tutor is compared with all notes, so one bad note matters less there than in this eval.
- Not tried: give the grader StepVerify's `reference_solution`, so it can check the notes against the correct working (context element; would mainly help the case where the good note is graded against a bad reference).

### explanation_grader — 2026-12-05 (v5, models)
- v5 (v4 + 3 anchors from the few-shot split): false penalty 30.3% → 24.8% (CI 17.4–33.0), detection 97.0% → 93.9% (CI 87.9–98.5). Fixed 3 too-strict cases (`x_79b43171f547_heldout0/1`, `x_e5db9fca7767_heldout1`) but accepted 4 notes that name no error (`x_33aad3341d0a_heldout0` "Student has used the wrong number", `x_3336456c3f30_heldout1`, `x_a676116c18c9_heldout3`, plus the artefact `x_10987bef0445_heldout0`) and 2 more other-drill texts (`x_e15cade364cb_otherdrill0` "added instead of subtracted", `x_ac57bc2fea2f_otherdrill0`). By the cause tags: 10 grader errors vs v4's 6. Not kept
- Models on v4: Sonnet 27.5% / 98.5%, Opus 28.4% / 98.5%, all CIs overlap Haiku's; 165–170 of 175 verdicts shared. `model_capability` is not the cause; Haiku kept
