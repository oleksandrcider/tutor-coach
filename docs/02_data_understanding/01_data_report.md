# Data report (CRISP-DM phase 2)

Produced with the `data-audit` skill. Every number comes from a re-runnable script; stats files are in `stats/`.

```bash
cd scripts
uv run python audit_stepverify.py      # -> stats/stepverify.json
uv run python audit_mrbench.py         # -> stats/mrbench.json, figures/mrbench_v3_dev_key_dims.png
uv run python check_step_errors.py     # -> data/processed/stepverify_code_checks.jsonl (no LLM)
```

## Sources

| Dataset | Used for | Version | License | Source record |
|---|---|---|---|---|
| StepVerify (Daheim et al., EMNLP 2024) | Drills: problem, student solution, teacher-marked first wrong step, teacher description | HF revision `c80445d` | Not stated (builds on MathDial, CC BY 4.0) | `data/raw/stepverify/SOURCE.md` |
| MRBench (Maurya et al., NAACL 2025; BEA 2025 shared task) | Human reply-quality labels for the reply scorer (S2) | commit `bbef521` | CC BY-SA 4.0 | `data/raw/mrbench/SOURCE.md` |

## StepVerify

### Schema (from the file)

| Field | Content | Missing |
|---|---|---|
| `problem` | Word problem (median 47 words) | 0 |
| `topic` | Always "Math Word Problem" | 0 |
| `reference_solution` | Correct worked solution, last line = answer | 0 |
| `student_incorrect_solution` | List of steps (median 5, max 15); last item = bare final answer | 0 |
| `incorrect_index` / `incorrect_step` | First wrong step marked by the teacher (index matches the step text in 1,002/1,002) | 0 |
| `error_category` | One of 7 categories | 0 |
| `error_description` | Teacher's free-text description of the mistake (median 6 words) | **295** |
| `dialog_history` | 3 turns: teacher asks, student explains the solution, teacher replies | 0 |
| `student_correct_response` | Correct solution rephrased by a model | 0 |

1,002 annotations of **612 student solutions**, one solution per problem (612 problems). The student is an LLM prompted with a misconception (MathDial); the annotators are teachers.

### Distributions

- First wrong step: step 0 22%, 1 24%, 2 25%, 3 19%, 4+ 10% (relative position: median one third into the solution).
- Error category: misunderstanding of a question 29%, extra/missing quantity 24%, missing/wrong factual knowledge 14%, calculation error 13%, none of the above 9%, reached the correct answer and continued 7%, unit conversion 5%.

### Teacher agreement

235 solutions were annotated by 2–8 teachers (679 pairs of annotations of the same solution):

| Label | Same | Cohen's κ | Notes |
|---|---|---|---|
| First wrong step | 60% | 0.49 | within one step 87% |
| Error category | 30% | 0.13 | specific agreement: went past the answer 0.58, extra/missing quantity 0.38, misunderstanding 0.36, calculation 0.20, unit conversion 0.18, none 0.15, factual knowledge 0.13 |

Most confused category pairs: extra/missing quantity ↔ misunderstanding (89 pairs), calculation ↔ misunderstanding (51), calculation ↔ extra/missing quantity (50), factual knowledge ↔ misunderstanding (49).

### Deterministic checks on the marked steps (`check_step_errors.py`)

- Arithmetic in student steps is almost always correct: a computation such as "3 × 8 = 21" is wrong in **7 of 612 solutions (1%)**. Teachers labelled 112 solutions "calculation error"; code finds an arithmetic error in 3 of them, so the label mostly marks a wrong setup.
- The correct final answer appears in an earlier step and the student continued in 95 solutions (16%); a hand check of 6 cases found 4 genuine, 2 coincidental numbers.
- Parser validated on ~1,050 sampled computations (0 false alarms after fixes for algebra, fractions, percentages and chained computations).

### Drill pool under D-6 (majority step only)

Solutions with ≥ 2 teachers and a strict majority on the first wrong step: **162** (463 annotations, 51 of them minority steps). 147 have at least one description from a majority teacher. Error position: first step 36, middle 87, late 39. A pilot with a blind LLM check of the first wrong step on 8 multi-teacher solutions (`verify_stepverify.py --limit 8`) found the model's step right in 7 of 8 by hand check, and 16 of 23 teacher annotations matching it — single-teacher keys are not reliable enough to use without verification.

## MRBench

| Version | Dialogs | Responses | Labels |
|---|---|---|---|
| V1 | 192 (139 MathDial) | 1,589 | 8 dimensions |
| V2 | 200 (145 MathDial) | 1,655 | 8 dimensions, includes V1 |
| v3 dev | 300 (**224 MathDial**) | 2,476 | 4 key dimensions; labels identical to V2 where they overlap (5,972 of 5,972) |
| v3 test | 191 | 1,547 | no labels (shared-task test) |

Each dialog has replies from 7 LLM tutors and an expert (plus a novice in non-MathDial dialogs), each with **one gold label per dimension**; per-annotator labels are not in the files, so human agreement can't be computed.

v3 dev MathDial part (1,792 responses), used for the reply scorer:

| Dimension | Yes | To some extent | No |
|---|---|---|---|
| Mistake identification | 74.8% | 6.9% | 18.3% |
| Mistake location | 56.0% | 11.0% | 33.0% |
| Providing guidance | 54.7% | 23.4% | 21.9% |
| Actionability | 56.7% | 16.0% | 27.3% |

"Revealing of the answer" exists only in V1/V2 (145 MathDial dialogs in V2).

## Overlap

139 of the 612 StepVerify problems appear inside an MRBench v3 conversation (dev or test). Splits must group by problem so a problem never sits in two splits.

## Data quality issues and decisions

| # | Issue | Rows | Decision |
|---|---|---|---|
| Q1 | Error category: teachers agree 30% (κ 0.13); no subset or merge reaches usable agreement | 1,002 | **Not used for grading** (D-2); kept only as drill metadata, never shown as a key |
| Q2 | First wrong step: teachers agree 60% (within one step 87%); single teachers mark the wrong step fairly often | 1,002 | **Use only solutions with ≥ 2 teachers and a strict majority step** (D-6): 162 drills |
| Q3 | Missing teacher descriptions | 295 annotations | Explanation is graded against the majority teachers' descriptions; 15 of the 162 drills have none → their explanation is not graded |
| Q4 | Student solutions are written by an LLM; arithmetic slips are nearly absent (1%) | 612 | Keep; state as a limitation. Drills test setup and reading mistakes, not calculation |
| Q5 | Last solution item is the bare final answer, not a reasoning step | 612 | Keep it numbered (it can be the marked step), but treat it as part of the solution text |
| Q6 | MRBench: one label per reply, no annotator agreement | 1,792 | Report the reply scorer's agreement as agreement with one annotator |
| Q7 | Problem overlap StepVerify ↔ MRBench | 139 problems | Group splits by problem (`group_id`) |
| Q8 | No novice tutors with a known weakness in either dataset; StepVerify has no annotator ids and one solution per problem | — | Profile check (DM-6) uses MRBench's 8 repliers as tutors, with the profile from human labels as gold (reply family); the diagnosis profile is checked by unit tests (D-8) |
| Q9 | *Found in phase 3.* In some drills every majority teacher wrote that the student made no error (they still had to mark a step, and chose the bare final answer) | 2 of 162 drills (both dev) | **Drop** them after splits are assigned (`prepare_data.py`, `says_no_error`); the test set is unchanged. Pool: 160 drills |
| Q10 | *Found in S2 phase 3 (2026-12-06).* MRBench v3 has no reference solution (fields: `conversation_id`, `conversation_history`, `tutor_responses`); V1/V2 have `Ground_Truth_Solution` for their MathDial dialogs, which v3 contains | 224 MathDial dialogs | **Join** it by `conversation_id` into a separate file, else take the linked StepVerify drill's reference solution: dev 83 of 106 dialogs have one, test 78 of 99. The problem text and the student's solution are in every dialog's first two turns |

## Implications for the system

- **Diagnosis can be graded on the step and the explanation, not on a cause category.** The step is objective enough (κ 0.49 overall, cross-checked by a majority on every drill); categories are not.
- **The pool is small (162 drills).** Splits will be small; report confidence intervals. Each 20-drill assessment covers every weakness, since every drill tests every skill.
- **Error position varies enough to stratify drills** (first / middle / late).
- **Reply quality:** 224 MathDial dialogs × 8 replies give enough labelled examples to calibrate a reply scorer on the 4 key dimensions. "Revealing the answer" has labels only in V2 and is left out unless needed.

## Proposed taxonomy

Written to `data/taxonomy.yaml` from these findings and decisions D-1, D-2, D-6: step verdicts, explanation verdicts, MRBench dimensions and labels (exact strings from the data), error positions, and the weakness labels of both families. No classes were merged.
