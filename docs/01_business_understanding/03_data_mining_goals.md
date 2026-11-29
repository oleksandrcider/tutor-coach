# Data mining goals

Translates the business objective and success criteria from `01_business_goals.md` and `02_high_level_requirements.md` into data mining tasks, each with input, output, data, metric and target.

Targets marked **(required)** come from the requirements; targets marked **(agreed)** were agreed on 2026-11-29 (see [Decisions](#decisions)).

## From business objective to data mining goal

| Business | Data mining |
|---|---|
| Reduce expert time spent on training novice tutors | Produce, without expert involvement, a per-tutor profile whose top weakness matches the tutor's true weakness, so the expert starts the session already knowing where to focus |
| Experts need to trust the profile | Every weakness in the profile is backed by the tutor's own drill answers, and every automated judgement is validated against human/expert labels |
| Novices must not be discouraged or misled | Grading accepts valid alternatives to the expert decision; feedback is grounded in the expert decision for that item |

Expert time saved cannot be measured directly in the prototype (no real experts or tutors in the loop). Proxies used instead:
- **Profile accuracy** on simulated tutors (below, DM-6)
- **Drills needed**: how many drills a tutor must answer before the top weakness is stable — fewer drills = shorter assessment, less to review. Assessment length is set at about 20 drills (D-3)

## What a tutor does in one drill

1. Reads a BRIDGE conversation that ends with a student mistake.
2. Answers four guided questions (D-5; wording in `src/tutor_coach/drill_form.yaml`):
   - **What did the student get wrong?** — context for feedback
   - **Why do you think they made this mistake?** — parsed into an error type
   - **What will you do next, and why that approach?** — parsed into strategy (S2) and intention (feedback only)
   - **Your reply to the student** — scored for reply quality (S3)

The questions never show taxonomy labels or definitions, so the diagnosis remains the tutor's own. The system grades the tutor's error type and strategy against the expert's decision for the same item (BRIDGE), and judges the reply on the MRBench quality dimensions. The expert's intention is shown in feedback but not graded (D-2).

## Definition of "weakness"

A weakness is a pattern that repeats across drills, not a single wrong answer. Three families **(agreed, D-1)**:

| Family | Example | Evidence |
|---|---|---|
| Diagnosis | Labels `careless` errors as `misinterpret`; doesn't recognise guessing | Tutor's error type vs expert error type, per class |
| Strategy | Uses "explain a concept" regardless of error type; strategy doesn't fit the error | Tutor's strategy vs expert strategy and its valid alternatives |
| Reply quality | Reveals the answer; doesn't point to where the mistake is; reply not actionable | MRBench dimensions on the tutor's reply |

Exact weakness labels will be fixed in `data/taxonomy.yaml` after data understanding (some BRIDGE classes may be merged if they are too rare or too close).

A weakness is reported only if it occurs in at least *k* drills and at a rate clearly above the tutor's overall error rate **(agreed: k = 3)**. A tutor with no such pattern gets "no dominant weakness".

## Data mining tasks

| # | Component | Task type | Input → Output | Data | Metric | Target |
|---|---|---|---|---|---|---|
| DM-1 | Drill selector | Stratified sampling (deterministic) | Item pool → drill set of ~20 items | BRIDGE | Coverage of error types and strategies; class balance | Every weakness label covered ≥ 3 times in a 20-drill assessment **(agreed)** |
| DM-2 | Reasoning parser | Information extraction / multi-class classification | Answer to "why" → error type; answer to "what next" → strategy (intention extracted for feedback only, not scored) | BRIDGE labels; simulated answers with known labels; human-labelled sample | Macro-F1 per field, per-class P/R, confusion matrix | Error type macro-F1 ≥ 0.70 **(agreed)** |
| DM-3 | Decision grader | Classification: correct / valid alternative / wrong | Parsed decision + expert decision + alternatives → verdict | BRIDGE + valid-alternatives set | False-penalty rate; miss rate; κ vs human grading | False-penalty ≤ 10% **(required: "does not penalize valid alternatives"; threshold agreed)**; κ ≥ 0.6 **(agreed)** |
| DM-4 | Reply scorer | Ordinal classification (LLM judge) | Conversation + tutor reply → MRBench dimension labels | MRBench human annotations | Per-dimension macro-F1, weighted κ vs MRBench | κ ≥ 0.6 on mistake identification and guidance **(agreed)**; compared with a majority-class baseline |
| DM-5 | Feedback generator | Grounded text generation | Item + tutor answer + verdicts + expert decision → feedback and expert answer | BRIDGE expert replies and labels | Faithfulness (claims supported by expert decision); verdict consistency; helpfulness rubric + human spot-check | Faithfulness ≥ 0.90; verdict consistency 100% **(agreed)** |
| DM-6 | Profile aggregator | Aggregation and ranking (deterministic) | All verdicts for a tutor → ranked weaknesses with evidence | Simulated tutors with gold weakness | Top-1 accuracy, top-3 hit rate, false-weakness rate on competent tutors, accuracy vs number of drills | Top-1 ≥ 80% after ~20 drills **(required; drill count agreed)**; false-weakness on competent tutors ≤ 20% **(agreed)** |

Each component is judged against a baseline (majority class, keyword rules, or "always predict the most common weakness"), so a score shows how much the component adds.

## Data requirements

| Need | Source | Gap / plan |
|---|---|---|
| Items with expert decisions | BRIDGE (~700 items) | Enough for drills + dev/test; splits must be by conversation |
| Human quality labels on replies | MRBench | Overlaps with BRIDGE dialogs → deduplicate before splitting to avoid leakage |
| Valid alternatives to the expert decision | Not in either dataset directly | Build from strategy equivalence groups + well-rated MRBench replies for the same dialog |
| Tutors with a known true weakness | None | Simulated tutors (synthetic), generated by a different model than the graders |
| Human check of LLM judges | None | Small hand-labelled sample (~30 items per judge) |

## Out of scope for the prototype

- Measuring real expert time saved or real tutor improvement over time
- Subjects other than elementary math, languages other than English
- Live tutoring with real students; voice or video tutoring
- Training or fine-tuning models (prompted LLMs + deterministic code only, unless evaluation shows a need)

## Decisions

Agreed 2026-11-29.

| # | Question | Decision | Reason |
|---|---|---|---|
| D-1 | Which weakness families does the profile cover? | All three: diagnosis, strategy, reply quality | Uses both datasets fully: BRIDGE for diagnosis and strategy, MRBench for reply quality |
| D-2 | Is the tutor's intention graded? | No — intention is shown in feedback only and does not count toward weaknesses | Intention has many fine-grained classes and is hard to grade reliably |
| D-3 | How long is one assessment? | About 20 drills (roughly 30–40 minutes) | With a stratified drill set, each weakness can appear ≥ 3 times; longer is a heavy session for a novice |
| D-4 | Targets | Accepted as proposed: error-type macro-F1 ≥ 0.70; false-penalty ≤ 10%; judge κ ≥ 0.6; feedback faithfulness ≥ 0.90; false-weakness on competent tutors ≤ 20%; weakness reported after ≥ 3 occurrences | Starting points; any change after the data audit is logged as a CRISP-DM back-loop to phase 1 |
| D-5 | How does a tutor explain their reasoning? (added 2026-11-29, back-loop from S1 phase 3) | Guided free text: four fixed questions (what went wrong / why / what next and why / reply); no labels shown before the answer. Labels may be revealed afterwards in feedback | One short answer per concept makes parsing more reliable without turning diagnosis into multiple choice (a label list would let a blind guess score 25% and inflate the profile) |
