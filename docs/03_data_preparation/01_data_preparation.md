# Data preparation (CRISP-DM phase 3, slice S1)

Produced with the `prepare-splits` skill. Run: `uv run python scripts/prepare_data.py` (re-running from raw gives identical files; checked by hashing two runs). Log and split counts: `data/processed/SPLITS.md`.

## 3.1 Select data

| Data | Used | Why |
|---|---|---|
| StepVerify solutions with ≥ 2 teachers and a strict majority on the first wrong step | 162 drills | D-6 / data report Q2: single-teacher steps are not reliable enough |
| StepVerify solutions with one teacher, or no majority | not used | 377 single-teacher, 73 without a majority |
| Drills where every majority teacher says there is no error | dropped (2, both dev) | Q9: no mistake to find. Dropped after splits are assigned, so no other drill changes split |
| Teacher descriptions from the majority teachers | reference for explanations | Q3; 15 drills have none (explanation not graded there) |
| StepVerify error categories | metadata only | D-2 / Q1 |
| StepVerify teacher reply (3rd dialog turn) | metadata only | It often points at the mistake ("How do you know his friend has 12 tyres?"), so it is never shown to the tutor |
| MRBench v3 dev, MathDial dialogs | 224 reply-quality items (1,792 labelled replies) | Q6; for the reply scorer (S2) |
| MRBench V1/V2, v3 test, non-MathDial dialogs | not used | V1/V2 are contained in v3 dev; v3 test has no labels; other dialogs are a different source |

## 3.2 Clean data

Row counts (from the script log): 1,002 annotations → 612 solutions → 235 with ≥ 2 teachers → 162 with a strict majority step (147 with a description) → 160 after dropping 2 "no error" drills (Q9). MRBench: 300 v3 dev dialogs → 224 MathDial. Whitespace is stripped; no text is edited.

## 3.3 Construct data

Each drill (`data/processed/drills_<split>.jsonl`):

| Field | Shown to the tutor? | Meaning |
|---|---|---|
| `problem`, `steps`, `student_explanation` | yes | What the drill shows (steps numbered from 0; the last item is the bare final answer) |
| `accepted_step` | no | Majority teachers' first wrong step (the key, D-6) |
| `teacher_descriptions` | no (feedback only) | Majority teachers' descriptions of the mistake |
| `error_position` | no | first / middle / late, for stratifying |
| `teacher_steps`, `n_teachers` | no | All teachers' steps (to report minority-step answers) |
| `teacher_categories`, `teacher_reply`, `reference_solution`, `reference_answer` | no | Metadata; reference solution is used in feedback |

`data/taxonomy.yaml` holds the label sets.

**Explanation-grader reference items** (`data/processed/explanation_refs_<split>.jsonl`). There is no hand labelling (D-8), so the gold comes from the teachers' own descriptions:

| Kind | Built from | Gold | few-shot / dev / test |
|---|---|---|---|
| `heldout` | Drills with 2+ different majority descriptions: each description in turn is the "explanation", the others are the reference | not *different* (two teachers who chose the same step describe the same mistake) | 29 / 109 / 116 |
| `otherdrill` | Every drill with a description: one description from another drill in the same split with the same majority error category (seeded) | *different* | 13 / 66 / 66 |

Limits: a held-out reference is shorter than the full set (often one terse line), so false-penalty is measured on a harder case than real use. Other-drill descriptions usually mention another problem's quantities, so detection is an optimistic bound; some are generic ("student has missed a step in the calculation"), which tests the vague case.

## 3.4 Integrate data

`group_id` = hash of the normalized problem text. An MRBench dialog gets a drill's `group_id` when the drill's problem text appears in its history (87 of 224 dialogs); otherwise its own. Splits are assigned per group, so a problem never sits in two splits.

## 3.5 Format data and splits

Seed 20261129; shares few-shot 8% / dev 46% / test 46% per stratum. Drill groups are stratified by error position.

| Split | Drills | first / middle / late | Reply items (labelled replies) |
|---|---|---|---|
| few-shot | 13 | 3 / 7 / 3 | 19 (152) |
| dev | 73 | 17 / 40 / 16 | 106 (848) |
| test | 74 | 16 / 40 / 18 | 99 (792) |

Test files (drills, reply items, explanation refs) are frozen in `data/processed/test.sha256`; `evals.common.verify_test_hash()` refuses to evaluate if they change. Tests: `tests/test_prepare_data.py` (groups never cross splits, D-6 pool, no "no error" drills, teacher reply hidden, labels kept, explanation refs built only from the same split's annotations, test hash).
