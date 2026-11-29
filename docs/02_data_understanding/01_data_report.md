# Data report (CRISP-DM phase 2)

Covers tasks 2.1 *Collect initial data*, 2.2 *Describe data*, 2.3 *Explore data*, 2.4 *Verify data quality*. Produced 2026-11-29 with the `data-audit` skill.

Every number below is reproducible:

```bash
uv run python scripts/audit_bridge.py
uv run python scripts/audit_mrbench.py
uv run python scripts/audit_overlap.py
```

Full statistics: `stats/bridge.json`, `stats/mrbench.json`, `stats/overlap.json`. Figures: `figures/`. "Words" are whitespace-separated words, a rough proxy for tokens.

## 2.1 Sources

| Dataset | Source (pinned commit) | Files used | License | Details |
|---|---|---|---|---|
| BRIDGE | github.com/rosewang2008/bridge @ `a5b1d42` | `dataset/{train,validation,test}.json` | MIT | `data/raw/bridge/SOURCE.md` |
| MRBench | github.com/kaushal0494/UnifyingAITutorEvaluation @ `bbef521` | `MRBench_V1.json`, `MRBench_V2.json`, `mrbench_v3_devset.json`, `mrbench_v3_testset.json` | CC BY-SA 4.0 (README) | `data/raw/mrbench/SOURCE.md` |

MRBench's CC BY-SA 4.0 license means any derived dataset we publish (e.g. processed splits) must carry the same license and attribution. Raw files are read-only; SHA-256 hashes are in each `SOURCE.md`.

## 2.2 Describe data

### BRIDGE — 700 rows (train 419 / validation 71 / test 210)

| Field | Meaning (repo README) | Empty |
|---|---|---|
| `c_id` | Conversation id, `<session>_<turn>` | 0 |
| `lesson_topic` | e.g. `3.4B.Rounding Whole Numbers` | 0 |
| `c_h` | Conversation history: list of `{id, text, time, user}`; always exactly 4 turns, last turn always the student (700/700) | 0 |
| `c_r` | Original (novice) tutor's reply, 1–6 turns (median 3) | 0 |
| `c_r_` | Expert's reply, 1–4 turns (median 1, median 17 words) | 0 |
| `c_revision` | Expert's reply continued as a short role-play with the student (not documented in README) | 0 |
| `e` | Error type chosen by the expert | 0 |
| `z_what` | Strategy chosen by the expert | 0 |
| `z_why` | Intention chosen by the expert | 0 |

Conversation history is short: median 24 words (range 8–62). 208 distinct lesson topics; topic prefixes span grades 1–8 (grade 3–5: 555 rows; grades 6–8: 71; 4 rows without a grade prefix).

Label definitions come from the annotation prompt in the BRIDGE repo (`prompts/task1_infer_error/gpt4.txt`, `prompts/task2_strategy/gpt4.txt`):

| Error type label | Definition given to annotators |
|---|---|
| `guess` | Student does not seem to understand or guessed the answer |
| `misinterpret` | Student misinterpreted the question |
| `careless` | Student made a careless mistake |
| `right-idea` | Student has the right idea, but is not quite there |
| `imprecise` | Student's answer is not precise enough **or the tutor is being too picky about the form of the answer** |
| `diagnose` | **Not sure**, but I'm going to try to diagnose the student |
| free text | "None of the above" — annotator wrote their own description |

Strategies: explain a concept, ask a question, provide a hint, provide a strategy, provide a worked example, provide a minor correction, provide a similar problem, simplify the question, affirm the correct answer, encourage the student, other. Intentions: 10 options + other (see prompt file).

### MRBench

| Version | Dialogs | Responses | Annotated | Dimensions | Source |
|---|---|---|---|---|---|
| V1 | 192 | 1,589 | 1,589 | 8 | MathDial 139, Bridge 53 |
| V2 | 200 | 1,655 | 1,655 | 8 | MathDial 145, Bridge 55 |
| v3 dev | 300 | 2,476 | 2,476 | 4 (MI, ML, PG, AC) | MathDial 224, Bridge 76 (inferred from id format) |
| v3 test | 191 | 1,547 | **0** | — | MathDial 172, Bridge 19 (inferred) |

Schema differs by version: V1/V2 use `anno_llm_responses` and carry `Data`, `Split`, `Topic`, `Ground_Truth_Solution`; v3 uses `tutor_responses` and has only `conversation_id`, `conversation_history`. Tutors: 8 LLM/expert tutors per dialog (`Sonnet`, `GPT4`, `Gemini`, `Llama318B`, `Llama31405B`, `Mistral`, `Phi3`, `Expert`) plus `Novice` on Bridge dialogs only; v3 test anonymises tutors (`Tutor_1`…`Tutor_9`). V1/V2 spell the dimension `humanlikeness` (lowercase), unlike the README.

Version relations: all 188 unique V1 ids are in V2; 182 of 195 unique V2 ids are in v3 dev; v3 dev and v3 test share no ids. For the 5,972 (dialog, tutor, dimension) labels present in both V2 and v3 dev, labels are identical (0 differences).

## 2.3 Explore data

### BRIDGE label distributions (canonical labels only)

![error type](figures/bridge_e.png)

| Error type | n | % | | Strategy | n | % |
|---|---|---|---|---|---|---|
| guess | 239 | 37.1 | | ask_question | 212 | 32.1 |
| right-idea | 129 | 20.0 | | explain_concept | 137 | 20.8 |
| diagnose (= unsure) | 128 | 19.9 | | provide_hint | 63 | 9.5 |
| careless | 55 | 8.5 | | provide_strategy | 56 | 8.5 |
| imprecise | 48 | 7.5 | | provide_correction | 41 | 6.2 |
| misinterpret | 45 | 7.0 | | provide_similar_problem | 38 | 5.8 |
| *free text* | *56 rows* | | | simplify_question | 38 | 5.8 |
| | | | | affirm_correct_answer | 31 | 4.7 |
| | | | | encourage_student | 24 | 3.6 |
| | | | | provide_example | 20 | 3.0 |
| | | | | *free text* | *40 rows* | |

Intention (not graded, D-2): `understand_topic` 35.7%, `hint_mistake` 13.5%, … `explain_mistake` 0.7% (rare, 5 rows); 31 free-text rows. Charts: `figures/bridge_z_what.png`, `figures/bridge_z_why.png`.

### Error type × expert strategy

![error x strategy](figures/bridge_error_x_strategy.png)

Experts spread their strategy choices: for every error type, 2–4 strategies each get ≥ 10% of items, and the most common strategy covers only 27–52% (`right-idea` → `explain_concept` 27%; `diagnose` → `ask_question` 52%). The data itself shows several acceptable strategies per error type.

### Expert agreement (the same conversation annotated twice)

241 `c_id` values appear twice (482 of 700 rows), always with identical conversation history and, in 240 cases, a different expert reply — i.e. two independent expert annotations of the same conversation. Agreement between the two:

| Label | Pairs | Agreement | Cohen's κ |
|---|---|---|---|
| Error type (all canonical) | 213 | 34.3% | 0.14 |
| Error type (both not `diagnose`) | 118 | 55.1% | 0.37 |
| Error type, 3 coarse groups (conceptual / partial / careless) | 118 | 65.3% | 0.40 |
| Strategy (fine) | 216 | 25.0% | 0.07 |
| Strategy, 4 coarse groups (elicit / tell / scaffold / affect) | 216 | 38.4% | 0.10 |
| Intention | 222 | 23.9% | 0.06 |

Most frequent error-type disagreements: `diagnose`–`guess` 46, `diagnose`–`right-idea` 27, `guess`–`right-idea` 18. Strategy: `ask_question`–`explain_concept` 24, `ask_question`–`provide_hint` 13, `explain_concept`–`provide_hint` 12.

### MRBench reply quality (v3 dev, 2,476 responses)

![key dims](figures/mrbench_v3_dev_key_dims.png)

| Dimension | Yes | To some extent | No |
|---|---|---|---|
| Mistake identification | 78.0% | 7.0% | 14.9% |
| Mistake location | 62.3% | 8.9% | 28.8% |
| Providing guidance | 56.8% | 20.3% | 22.9% |
| Actionability | 52.9% | 14.9% | 32.2% |

Novice replies (76 dialogs) are far weaker than expert replies on location (Yes 18.4% vs 65.7%), guidance (13.2% vs 68.3%) and actionability (3.9% vs 80.3%). MRBench has one gold label per response; per-annotator labels are not in the files, so annotator agreement cannot be computed.

### Overlap between MRBench and BRIDGE

| Measure | Count |
|---|---|
| Unique MRBench dialogs, all versions | 504 |
| Matched to a BRIDGE conversation | 108 (all Bridge-sourced MRBench dialogs; 0 numeric-id dialogs unmatched) |
| …by id rule (`c_id` without `_`) and text rule (last two turns) on the same item | 79 |
| …by text rule only / id rule only | 28 / 1 |
| Matched dialogs with MRBench labels (not only in v3 test) | 89 |
| BRIDGE rows touched by a match | 199 (train 111, validation 22, test 66) |
| MRBench `Novice` reply = BRIDGE `c_r` | 89 / 89 |
| MRBench `Expert` reply = a BRIDGE `c_r_` | 76 / 89 |

The text rule can match a generic ending (e.g. "is that your final answer? / yes") to more than one BRIDGE row, so 199 rows is an upper bound; treating every match as the same conversation is the conservative choice for leakage.

## 2.4 Verify data quality

| # | Issue | Rows | Recommended decision |
|---|---|---|---|
| Q1 | Free-text error labels instead of a category: "no mistake" (35), session logistics such as ending the session (17), other (4) | 56 rows; 28 conversations have only free-text error labels | **Drop** those rows from drills — no student mistake to diagnose |
| Q2 | Free-text strategy / intention labels (e.g. "Provided a visual aid", "Said goodbye") | 40 / 31 rows | **Keep** the item if the error type is canonical; treat the strategy as "other" (not gradable) |
| Q3 | `diagnose` means the expert was *unsure* of the error type, not an error type | 128 rows (19.9% of canonical) | **Exclude from error-type grading**; keep for strategy and reply quality |
| Q4 | Same conversation annotated by two experts who often disagree (κ 0.37 on error type without `diagnose`; 0.07 on strategy) | 241 conversations | **Merge** into one drill per conversation; **both** annotations count as acceptable answers |
| Q5 | Official BRIDGE splits leak: 134 repeated conversations and 131 sessions (344 rows) span splits | 344 rows | **Re-split** by session id (`c_id` prefix), not the official splits |
| Q6 | Expert reply opens by affirming the student ("Correct!", "Great job") — student was essentially right | 40 rows, 27 labelled `imprecise` | **Exclude `imprecise` from error-type grading** (T-4); keep the item for strategy and reply quality |
| Q7 | MRBench–BRIDGE overlap | 108 dialogs ↔ up to 199 BRIDGE rows | **Same `conv_id`** for matched pairs before splitting |
| Q8 | MRBench v3 test has no labels | 191 dialogs | **Exclude** from evaluation |
| Q9 | MRBench duplicate ids / histories (V2: 5 ids; v3 dev: 13 histories) | 5 / 13 | **Deduplicate** by normalised history |
| Q10 | Topics outside grades 1–5 (grades 6–8, no prefix) | 75 rows | **Keep** — still school math, short conversations |
| Q11 | Rare classes: intention `explain_mistake` (5); strategies `provide_example` (20), `encourage_student` (24) | — | Intention not graded (D-2); keep rare strategies, report per-class |
| Q13 | Could `c_revision` (expert continuation) be used to correct error types? It is written by the annotator, not transcribed: 700/700 continuations start with that expert's own reply, all 2,573 turns are flagged `is_revised`, none carry the transcript `id`/`time`, and the two experts on a repeated conversation imagined different student turns in 238/241 cases. The continuation acts out the expert's own diagnosis (e.g. "prime" for 39: the `right-idea` expert writes a student who explains their reasoning, the `guess` expert writes one who needs scaffolding) | 700 rows | **Don't relabel from continuations** (circular). Keep as `expert_continuation` for feedback only (added 2026-11-29) |
| Q12 | Very short context: every BRIDGE history is exactly 4 turns (median 24 words, min 8); some open with filler ("Sounds great.", "Let's get started."), and the student's answer is often one word — a cause of the guess/right-idea ambiguity (T-5). MRBench MathDial histories are much longer (median ~220 words) | 700 rows | **Keep** — it is what a drill shows the tutor; always show `lesson_topic` with the history; no rows dropped for length |
| Q14 | Can more context be recovered for the 4-turn histories? (checked 2026-11-29, after the user hit a drill where the student's earlier answer is missing) No public source has it: the BRIDGE repo holds only the excerpts plus model outputs; MRBench copies the same 4 turns for all 89 matched conversations; only 4 of 700 rows have their preceding turn in another row of the same session. The paper (Wang et al. 2024, §3, §4.3, §9) says the history is the lesson topic plus "the last 5 conversation messages" (the release has 4 turns), that the platform has a whiteboard, that students answer by chat **or voice recording**, and that questions are sometimes only on the whiteboard. Full transcripts are under a data-use agreement with an unnamed provider and school district (FERPA). Experts flagged missing context themselves: `diagnose` on 128/700 rows; 38 of 167 gradable dev drills have one graded expert label and one `diagnose` | 700 rows | **Don't reconstruct context with an LLM** (it would invent data). Measure instead: tutors (human sample) can flag "not enough context"; compare the flags with two deterministic rules (another expert said `diagnose`; mistake is the student's only message: 81/167 dev) before choosing a drill filter. Without the `diagnose`-mixed drills every type keeps ≥ 14 dev drills, so 5 per type stays feasible |
| Q15 | How many gradable dev drills can be diagnosed from the shown context? LLM screen (`scripts/screen_diagnosable.py`, `diagnosability_screen/v1`, sees only topic + history), Haiku 5.5 and Sonnet 5.5, agree on 149/167. **Both say diagnosable: 38/167 (23%)** — guess 17/84, misinterpret **2/16**, careless 9/20, right-idea 10/47; disagree 18. Diagnosable drills are mostly self-contained arithmetic ("What is 4 times 4?" → 12); the rest lack the problem the student is answering. Signals: when another expert said `diagnose`, Sonnet rates 8% diagnosable vs 28%; content-free answers ("done", "yes") 7% vs 27%; "mistake is the only student message" makes no difference (22% vs 24%). Not yet checked by a human | 167 dev | **Pending decision.** Review list for the user: `evals/human/diagnosability_review.md`. Misinterpret can't be drilled from diagnosable BRIDGE items (it needs the question, which is usually missing) |
| Q16 | Can MathDial replace or extend BRIDGE for S1? (`scripts/audit_mathdial.py`, `stats/mathdial.json`; source in `data/raw/mathdial/SOURCE.md`) 2,861 conversations (train 2,262 / test 599) over 1,111 GSM8K problems (318 problems appear in both splits). Every row has the problem, the correct solution and the student's wrong worked solution (0 nulls; 0 "wrong" solutions whose final number equals the correct one), so drills are always diagnosable. But the student is an LLM, and **there are no expert error-type labels**: (a) `student_profile` is the error the LLM was told to make — 6 categories, 15–18% each (what the problem asks; underlying ideas; relevant vs irrelevant information; number order / operation; required steps; problem type), with no category for a careless slip or a nearly-right answer; (b) `teacher_described_confusion` is one teacher's free text (median 12 words, 2,812 unique of 2,861; 13 empty), no second annotator; (c) teacher moves per turn (focus 37%, generic 24%, probing 23%, telling 17%) are a coarser taxonomy than BRIDGE strategies. MRBench MathDial items matched by problem text: 0 of 224 (not investigated) | 2,861 rows | **Not used for S1 grading.** Ground truth would be our own mapping of profiles or free text onto the 4 types, not expert decisions, and two types (careless, right-idea) have no source category |
| Q17 | What does StepVerify give as a BRIDGE replacement? (`scripts/audit_stepverify.py`, `stats/stepverify.json`; source in `data/raw/stepverify/SOURCE.md`) 1,002 teacher annotations of **612 student solutions** (one LLM-student solution per problem, all problems from MathDial: 556 in its train, 231 in its test, some in both). Every row has the problem, the reference solution, the student's solution split into steps (median 5), the **first wrong step** (index matches the step text 1,002/1,002), an **error category** (7 values: misunderstanding of a question 29%, extra/missing quantity 24%, missing/wrong factual knowledge 14%, calculation error 13%, none of the above 9%, went past the correct answer 7%, unit conversion 5%), a free-text **error description** (empty in 295; median 6 words) and a 3-turn dialog. **235 solutions were annotated by 2–8 teachers (679 pairs), so agreement is measurable: first wrong step — same step 60% (κ 0.49), within one step 87%, strict majority in 162/235; error category — same 30% (κ 0.13; 36% without "none of the above")**, most confused: extra/missing quantity vs misunderstanding of a question (89 pairs). 106 of the 612 problems appear inside MRBench histories | 1,002 rows | **Error category is not usable as ground truth** (teachers agree less than BRIDGE's experts, κ 0.13 vs 0.37). **The first wrong step is** (moderate agreement; accept any teacher's step, as with BRIDGE's "any expert" rule). Splits must be grouped by problem (MathDial + MRBench overlap) |
| Q18 | Is there a subset where teachers agree on the error *category*? (StepVerify, 679 pairs) Specific agreement per category: went past the correct answer 0.58, extra/missing quantity 0.38, misunderstanding of a question 0.36, calculation error 0.20, unit conversion 0.18, none of the above 0.15, wrong factual knowledge 0.13. When the two teachers picked the same step: κ 0.18 (vs 0.05 when they didn't). Merging categories raises raw agreement but not κ (comprehension vs execution: 67%, κ 0.16); the best merge found by trying every grouping (exploratory, fitted to these pairs) is "went past the answer" vs everything else, κ 0.57, which covers 7% of rows. Solutions with ≥3 teachers and a strict category majority: 36. For comparison, BRIDGE per-type specific agreement: careless 0.47, guess 0.46, imprecise 0.41, right-idea 0.26, misinterpret 0.24 | 679 pairs | **No usable subset for grading the cause.** Only "went past the correct answer" is recognised consistently, and it's really a *where* error |
| Q19 | How much of the error-category space can code decide? (`scripts/check_step_errors.py`, no LLM; output `data/processed/stepverify_code_checks.jsonl`) Parser for "a op b = c" computations checked on ~1,050 sampled computations from fresh samples (0 false alarms after fixes for algebra, fractions, percents and chains). Over 612 solutions (559 contain computations): **wrong arithmetic in 7 solutions (1%)**, 5 of them at a teacher-marked step. Teachers put "calculation error" on 112 solutions; code finds an arithmetic error in **3** of them, so that label almost never means arithmetic. **"Went past the answer" (correct answer stated in an earlier step, final answer different): 95 solutions (16%)**; teachers used the label on 55, code detects 43 of those; of 6 code-only cases checked by hand, 4 were genuine and 2 were coincidental numbers ("3 more days" when the answer is 3) | 612 solutions | **Code decides ≤ 16% of solutions**, and only for one type. The other ~85% are setup/comprehension errors (quantity, relationship, misreading, facts), which code can't separate. A codebook would rest almost entirely on the quantity vs relationship split, unverified. Decision pending: drop error categories and build the profile from gradable skills |

## Implications for the system

1. **Drill pool.** 459 unique conversations; 371 have at least one graded error type (after T-1, T-3, T-4); 444 have a canonical strategy. Conversations per graded error type: guess 203, right-idea 119, careless 46, misinterpret 42 — enough for a 20-drill assessment to show each type ≥ 3 times (DM-1).
2. **Grading against a single expert is not reliable.** Two experts agree on the error type only 55% of the time (κ 0.37) and on strategy 25% (κ 0.07). A grader that compares a tutor with one expert label would mark a second expert "wrong" about half the time on diagnosis and three quarters of the time on strategy — directly against the "do not penalize valid alternatives" criterion. Consequences:
   - Error type: accept any label given by an expert for that conversation; expert–expert agreement (55%) is the realistic ceiling for tutor–expert exact match.
   - Strategy: exact match is not meaningful even at coarse level (κ 0.10). Strategy should be graded as "acceptable for this error type and conversation" — using the error type × strategy distribution and MRBench-rated replies as evidence — not as equality with one expert.
   - Adopted as T-2 (acceptable-set grading). This fits DM-3's valid-alternatives requirement, so no phase-1 decision changes.
3. **Valid alternatives already exist in the data:** the second expert annotation (241 conversations) and 8–9 MRBench-rated replies per conversation for 89 BRIDGE conversations.
4. **Reply scorer gold:** MRBench v3 dev, 2,476 labelled responses on the 4 dimensions the reply-quality family needs. Labels are skewed (mistake identification 78% "Yes"), so macro-F1 and a majority-class baseline are required (DM-4).
5. **Realistic novice behaviour:** 89 real novice replies with quality labels can be used to check that simulated tutors look like real novices (`simulate-tutors`).
6. **Leakage:** splits must be built on session id, with MRBench matches sharing the BRIDGE conversation's id (`prepare-splits`).
7. **Synthetic data is needed only for tutors with a known weakness.** Neither dataset has the same tutor answering many items, so the profile (DM-6) cannot be evaluated on real tutors; simulated tutors fill that gap (`simulate-tutors`). Drill items, expert decisions and reply-quality labels all come from real data.

## Taxonomy decisions

Agreed 2026-11-29; written to `data/taxonomy.yaml`.

| # | Question | Decision |
|---|---|---|
| T-1 | How to handle `diagnose` (expert unsure, 128 rows)? | Excluded from error-type grading; item still used for strategy and reply quality |
| T-2 | How to grade strategy, given κ 0.07? | Acceptable-set grading: correct if plausible for that error type and conversation (both expert annotations, error × strategy data, MRBench-rated replies) — not exact match to one expert |
| T-3 | Free-text error labels (56 rows)? | Dropped from drills |
| T-4 | Keep `imprecise` as a graded error type? | No — excluded from error-type grading like `diagnose`; item still used for strategy and reply quality. Reason is its meaning ("tutor too picky"), not reliability: its specific agreement (45%) is similar to guess (47%) and careless (49%) |
| T-5 | Merge `guess` and `right-idea`? | No — kept separate, graded as distinct types (no partial credit). The distinction drives remediation (experts answer `right-idea` with a correction 15× vs 3× for `guess`). Known limitation: this boundary causes 18 of 39 expert disagreements on graded types (merging would raise agreement from 59.8% to ~78%); single-annotated items will mark some defensible tutor answers wrong |

Effect: **4 graded error types** — guess, misinterpret, careless, right-idea. 371 unique conversations have at least one of them (guess 203, right-idea 119, careless 46, misinterpret 42), enough for a 20-drill assessment to show each type ≥ 3 times. Expert–expert agreement on these 4 types: 59.8% (κ 0.37, 97 pairs) — the realistic ceiling for exact tutor–expert agreement.

No classes were merged: coarse groups raised expert agreement only slightly (error type κ 0.37 → 0.40; strategy 0.07 → 0.10), not enough to justify losing detail.
