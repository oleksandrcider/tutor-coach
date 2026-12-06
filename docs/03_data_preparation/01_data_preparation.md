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

Test files (drills, reply items, explanation refs, and since S2 reply refs and profile assessments) are frozen in `data/processed/test.sha256`; adding the S2 files left the earlier three hashes unchanged; `evals.common.verify_test_hash()` refuses to evaluate if they change. Tests: `tests/test_prepare_data.py` (groups never cross splits, D-6 pool, no "no error" drills, teacher reply hidden, labels kept, explanation refs built only from the same split's annotations, reply refs and assessments, test hash).

## S2: MRBench dialogues that contain a drill (2026-12-06)

D-10 puts the reply question on StepVerify drills, where no reply labels exist. 43 MRBench dev dialogues (31 drills, 344 rated replies) open with a dev drill's student solution word for word, so their labels are the only human ratings of replies to a drill's student. Annotators rated each reply in the context of the whole dialogue, though, so the labels carry over to the drill framing only if the dialogue hasn't moved past the original solution.

Each of the 43 was read and given a `dialogue_state` with a one-line reason (`evals/gold/reply_drill_overlap_dev.jsonl`). This was done by Claude at the user's request, with criteria fixed before reading. It is a selection of items, not a grading label:

| State | Rule | Dialogues |
|---|---|---|
| close | Since the solution, the tutor only asked for a walk-through or said there is an error without locating it; the student still holds the original solution | 13 (11 drills) |
| partial | The student still holds the original wrong answer, but the tutor pointed at the mistake or its step, or narrowed the talk to a sub-question | 19 |
| moved | The student's latest turn changes the solution: new answer, new error or a partial fix | 11 |

A rule based only on the answer ("the student still gives the original answer") would wrongly keep 3 moved dialogues (same final answer, new reasoning or a partial fix). The test split's overlap dialogues have not been read.

## S2: reply references and profile assessments (2026-12-06)

Both come from `scripts/prepare_data.py` (re-running gives identical hashes) and are written to new files, so the S1 files are unchanged.

**Reply references** (`reply_refs_<split>.jsonl`, Q10). One row per reply item:
- `reference_solution`: from MRBench V1/V2 (`Ground_Truth_Solution`, matched by `conversation_id`), otherwise from the StepVerify drill whose solution the dialogue contains, otherwise none.
- `drill_id`: that drill, when every step of its solution appears in the dialogue (the D-10 link).

| Split | V1/V2 | StepVerify | none | linked to a drill |
|---|---|---|---|---|
| few-shot | 12 | 3 | 4 | 8 |
| dev | 69 | 14 | 23 | 43 |
| test | 64 | 14 | 21 | 33 |

Reply scorer v1 doesn't use the reference solution. It is there in case error analysis shows the scorer needs the correct answer.

**Profile assessments** (`profile_assessments_<split>.jsonl`, DM-6). Each split's reply items are shuffled once (seed `20261129:<split>:assessments`) and cut into disjoint 20-item assessments; the remainder is left out. All 8 MRBench repliers answer the same assessments, so their profiles are compared on the same dialogues. Dev: 5 assessments × 8 repliers = 40 (100 of 106 items). Test: 4 × 8 = 32 (80 of 99). Few-shot: none (19 items).

