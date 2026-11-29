# Data preparation (CRISP-DM phase 3) — slice S1

Covers tasks 3.1–3.5 for slice S1 (diagnosis). Produced 2026-11-29 with the `prepare-splits` skill. Applies only the decisions in `docs/02_data_understanding/01_data_report.md` (Q1–Q12) and `data/taxonomy.yaml` (T-1..T-5).

Reproduce (identical hashes on every run, checked):

```bash
uv run python scripts/prepare_data.py
uv run pytest tests/test_prepare_data.py
```

Outputs in `data/processed/`: `bridge_{fewshot,dev,test}.jsonl`, `mrbench_{fewshot,dev,test}.jsonl`, `alternatives.jsonl`, `test.sha256`, `SPLITS.md` (seed, run log, hashes). Human sample: `evals/human/s1_tutor_answers.jsonl`.

## 3.1 Select data

| Data | Used | Reason |
|---|---|---|
| BRIDGE (all 700 rows) | Yes | Drill items and expert decisions |
| MRBench V1, V2, v3 dev | Yes, merged into one record per dialog | Reply-quality labels (S3); linked to BRIDGE now so splits don't leak later |
| MRBench v3 test | No | No labels (Q8) |
| BRIDGE `c_revision` (expert continuation) | Kept as `expert_continuation` | May help feedback; not graded |

## 3.2 Clean data

| Step | Rows before → after | Decision |
|---|---|---|
| Group BRIDGE rows by `c_id` | 700 rows → 459 conversations | Q4: one item per conversation, all expert annotations kept |
| Drop annotations with a free-text error type | 56 annotations dropped | T-3 / Q1 |
| Drop conversations left with no annotation | 459 → 431 (28 dropped) | T-3 |
| Free-text strategy / intention → `other` (raw text kept in `*_raw`) | 0 dropped | Q2 |
| Text: non-breaking spaces → spaces, whitespace collapsed; wording unchanged | — | MRBench histories contain `\xa0` |
| Merge MRBench versions by `conversation_id` | 692 labelled records → 313 dialogs | Q9; V1/V2 dimension `humanlikeness` renamed `Humanlikeness` |

## 3.3 Construct data

- **`conv_id`** = `c_` + first 12 hex of SHA-256 of the normalised BRIDGE history. A MRBench dialog matched to exactly one BRIDGE conversation takes that `conv_id` (89 dialogs); others get `m_` + hash of their own history.
- **`acceptable_error_types`** = every graded error type given by any expert for the conversation (T-1, T-4: `diagnose` and `imprecise` never count). 371 of 431 items are diagnosis-gradable.
- **`primary_error_type`** = the most frequent graded label among the experts (first annotation breaks ties); used only for stratification and balancing drills.
- **`data/taxonomy.yaml`** — from phase 2 (T-1..T-5).
- **Simulated tutors** — 15 personas × 20 dev drills = 300 answers with exact gold; see `02_simulated_tutors.md`.

## 3.4 Integrate data

Splits are assigned to **connected groups**, never to rows or single conversations. A group joins:
- all conversations from the same BRIDGE tutoring session (Q5),
- every MRBench dialog matched to one of those conversations by id or by text (Q7) — a dialog whose text matches several BRIDGE conversations joins all of them,
- MathDial dialogs on the same math problem (same question text), and dialogs with identical histories (Q9).

## 3.5 Format data and splits

Seed `20261129`; shares fewshot 10% / dev 45% / test 45%; greedy assignment of whole groups balancing primary error type, not-gradable items and MRBench dialog counts.

| Split | BRIDGE items | guess | misinterpret | careless | right-idea | not gradable | MRBench dialogs (responses) | Groups |
|---|---|---|---|---|---|---|---|---|
| fewshot | 43 | 18 | 3 | 5 | 11 | 6 | 31 (248) | 74 |
| dev | 194 | 84 | 16 | 20 | 47 | 27 | 141 (1,171) | 220 |
| test | 194 | 84 | 16 | 20 | 47 | 27 | 141 (1,174) | 220 |

Counts are by *primary* label; contested items also carry their second label (e.g. misinterpret appears as an acceptable label on more items than the primary count shows). Few-shot MRBench dialogs are all MathDial — no Bridge-sourced reply-quality examples are in the few-shot pool.

**Test set is frozen:** SHA-256 of `bridge_test.jsonl` and `mrbench_test.jsonl` are in `test.sha256`; `tests/test_prepare_data.py` fails if either file changes. Evals must verify the hash before a test run.

## Valid alternatives (S1 scope)

`alternatives.jsonl` has one row per BRIDGE item:
- `acceptable_error_types`: each label with `source: expert_annotation` and how many experts chose it. 39 items are `contested` (two experts gave different graded labels); a tutor matching either expert is correct.
- `acceptable_strategies`: `null` for now. Strategy equivalence groups and MRBench-rated replies (T-2) are built in slice S2, with the groups confirmed by the user.

## Human-labelled sample

`evals/human/s1_tutor_answers.jsonl`: 32 dev items, 8 per graded error type, 8 contested. Each item carries the four drill-form questions (D-5: what went wrong / why / what next / reply) with empty answers, plus `intended_error_type`, for the user to fill in as a tutor (guide: `evals/human/README.md`). Gold for the reasoning parser (DM-2) on real, non-simulated text.

## Checks (`tests/test_prepare_data.py`, `tests/test_drill_form.py`, `tests/test_simulation.py` — 14 passing)

`test_drill_form.py` fails if the drill-form wording names any taxonomy label (D-5 rule).


Test files match the frozen hash; no `group_id`, `conv_id` or `session_id` appears in two splits (BRIDGE and MRBench together, including MRBench→BRIDGE matches); all labels follow the taxonomy; `acceptable_error_types` equals the experts' graded labels; alternatives cover every item; MRBench uses only labelled versions; the human sample is dev-only.

## Open for S1 phase 3

- ~~Simulated tutors~~ — done (`02_simulated_tutors.md`); a test-split population is still needed before final evaluation.
- User fills in the human sample (can run in parallel with modeling; needed before reporting parser results).
