# Data mining goals

Translates the business objective and success criteria from `01_business_goals.md` and `02_high_level_requirements.md` into data mining tasks, each with input, output, data, metric and target.

Targets marked **(required)** come from the requirements; targets marked **(agreed)** were agreed on 2026-11-29; targets marked **(proposed)** were drafted on 2026-11-30 after D-8 and await confirmation (see [Decisions](#decisions)).

## From business objective to data mining goal

| Business | Data mining |
|---|---|
| Reduce expert time spent on training novice tutors | Produce, without expert involvement, a per-tutor profile whose top weakness matches the tutor's true weakness, so the expert starts the session already knowing where to focus |
| Experts need to trust the profile | Every weakness in the profile is backed by the tutor's own drill answers, and every automated judgement is validated against the human annotations in the datasets |
| Novices must not be discouraged or misled | Explanations and replies are graded on meaning and quality, not on matching one model answer; feedback is grounded in the teachers' annotations for that drill |

Expert time saved cannot be measured directly in the prototype (no real experts or tutors in the loop). Proxies used instead:
- **Profile accuracy** on real tutors' answers: MRBench's eight repliers, each treated as a tutor (below, DM-6)
- **Drills needed**: how many drills a tutor must answer before the top weakness is stable — fewer drills = shorter assessment, less to review. Assessment length is set at about 20 drills (D-3)

## What a tutor does in one drill

1. Reads a word problem and a student's worked solution, numbered step by step, plus the student's short explanation of it.
2. Answers three questions (D-5):
   - **Which step is the first wrong one?** — picked from the numbered steps; graded exactly
   - **What exactly is wrong in that step?** — free text; compared with the teachers' descriptions
   - **What would you say to the student?** — free text; scored for reply quality

The drill never shows the teachers' step or descriptions before the tutor answers. They are shown afterwards in feedback, with the reference solution.

## Definition of "weakness"

A weakness is a pattern that repeats across drills, not a single wrong answer. Two families **(agreed, D-1)**:

| Family | Weaknesses | Evidence |
|---|---|---|
| Diagnosis | Misses the mistake (marks the wrong step); finds the step but explains the mistake wrongly or vaguely | Tutor's step vs the teachers' majority step; tutor's explanation vs the teachers' descriptions |
| Reply quality | Doesn't identify the mistake; doesn't point to where it is; gives no useful guidance; reply isn't actionable | MRBench dimensions applied to the tutor's reply |

Exact weakness labels will be fixed in `data/taxonomy.yaml` after data understanding.

A weakness is reported only if it occurs in at least *k* drills and at a rate clearly above the tutor's overall error rate **(agreed: k = 3)**. A tutor with no such pattern gets "no dominant weakness".

## Data mining tasks

| # | Component | Task type | Input → Output | Data | Metric | Target |
|---|---|---|---|---|---|---|
| DM-1 | Drill selector | Stratified sampling (deterministic) | Drill pool → set of ~20 drills | StepVerify | Coverage of error positions (early / middle / late step); every weakness observable | Every weakness can occur ≥ 3 times in a 20-drill assessment **(agreed)** |
| DM-2 | Step grader | Exact match (deterministic) | Tutor's step + teachers' majority step → correct / wrong | StepVerify | Unit tests; share of tutor answers matching a minority teacher's step (reported, since they count as wrong under D-6) | Correct by construction **(agreed)** |
| DM-3 | Explanation grader | LLM judge, binary classification | Problem + step + tutor's explanation + teachers' descriptions → same mistake / different (a wrong, or too vague, explanation is *different*) | StepVerify descriptions (D-8) | False-penalty rate: one majority teacher's description, held out and graded against the other majority teachers' descriptions, judged *different*; detection rate: a description of another drill's mistake (same error category) judged *different* | False-penalty ≤ 10% **(required: valid alternatives; threshold agreed)**; detection ≥ 80% **(proposed)** |
| DM-4 | Reply scorer | Ordinal classification (LLM judge) | Problem + solution + tutor reply → MRBench dimension labels | MRBench human annotations (MathDial part) | Per-dimension macro-F1, weighted κ vs MRBench | κ ≥ 0.6 on mistake identification and guidance **(agreed)**; compared with a majority-class baseline |
| DM-5 | Feedback generator | Grounded text generation | Drill + tutor answers + verdicts + teachers' step, descriptions and reference solution → feedback | StepVerify | Faithfulness (claims supported by the drill and annotations); verdict consistency with the graders | Faithfulness ≥ 0.90; verdict consistency 100% **(agreed)**. For the template v1 both hold by construction and are kept as regression checks; whether the shown verdict is right is the graders' accuracy (DM-2, DM-3); usefulness to a novice is not measured (D-9) |
| DM-6 | Profile aggregator | Aggregation and ranking (deterministic) | All verdicts for a tutor → ranked weaknesses with evidence | MRBench: each of the 8 repliers (expert + 7 LLMs) as a tutor, in 20-reply assessments (D-8) | Top-1 agreement between the profile built from the system's grades and the profile built from the human labels; false-weakness rate (a weakness the human-label profile doesn't have); agreement vs number of drills | Top-1 ≥ 80% after ~20 drills **(required; drill count agreed)**; false-weakness ≤ 20% **(agreed)** |

The data has no tutors with a known diagnosis profile. The diagnosis family is built by the same deterministic aggregator from the step grader (exact) and the explanation grader (DM-3, measured), and the aggregator is checked with unit tests.

Each component is judged against a baseline (majority class, a fixed template, or "always predict the most common weakness"), so a score shows how much the component adds.

## Data requirements

| Need | Source | Gap / plan |
|---|---|---|
| Drills with a teacher-agreed first wrong step | StepVerify (solutions with ≥ 2 teachers and a majority step) | About 160 solutions; splits must be by problem |
| Descriptions of the mistake | StepVerify teacher descriptions | Missing in about 30% of annotations |
| Human quality labels on replies | MRBench (MathDial conversations) | Some problems also appear in StepVerify → group by problem before splitting |
| Tutors with a known profile | MRBench: 8 repliers with ~100 human-labelled replies each per split | Reply family only; the expert and LLM repliers are not novices |
| Human reference for LLM judges | Reply scorer: MRBench labels. Explanation grader: StepVerify teachers' descriptions (held-out teachers, other drills' descriptions) | No hand labelling (D-8) |

## Out of scope for the prototype

- Grading the cause of a student's mistake (teachers agree on it only 30% of the time, κ 0.13)
- Grading the tutor's remediation strategy (no reliable labels)
- Measuring real expert time saved or real tutor improvement over time
- Real students: student solutions are written by an LLM acting as a student
- Subjects other than math word problems, languages other than English
- Live tutoring; voice or video tutoring
- Training or fine-tuning models (prompted LLMs + deterministic code only, unless evaluation shows a need)

## Decisions

Agreed 2026-11-29; D-8 added 2026-11-30; D-9 added 2026-12-05.

| # | Question | Decision | Reason |
|---|---|---|---|
| D-1 | Which weakness families does the profile cover? | Diagnosis (find and explain the mistake) and reply quality. Strategy is dropped | No reliable strategy labels: MathDial's teacher moves record one teacher's choice, not what is right |
| D-2 | Is the cause of the student's mistake graded? | No | Teachers who annotated the same solution chose the same error category 30% of the time (κ 0.13); no subset or merge reached usable agreement |
| D-3 | How long is one assessment? | About 20 drills | Each weakness can appear ≥ 3 times; longer is a heavy session for a novice |
| D-4 | Targets | Explanation judge false-penalty ≤ 10% (detection ≥ 80% proposed after D-8); reply scorer κ ≥ 0.6; feedback faithfulness ≥ 0.90; top-1 profile agreement ≥ 80% and false-weakness ≤ 20%; weakness reported after ≥ 3 occurrences | Starting points; any change after the data audit is logged as a CRISP-DM back-loop to phase 1 |
| D-5 | How does a tutor answer? | Three questions: pick the first wrong step from the numbered steps; explain what is wrong in it; write the reply. No labels shown | Picking the step needs no parsing and is graded exactly; the explanation and reply stay in the tutor's own words |
| D-6 | Which step counts as correct? | Only the step most teachers chose | Strictest, simplest key; answers matching a minority teacher count as wrong, and their share is reported |
| D-7 | Data and population | StepVerify for drills, MRBench (MathDial part) for reply quality; scope is multi-step math word problems (about middle-school level); LLM-written student solutions accepted as a limitation | Every drill is diagnosable (problem and full solution visible) and the step has measurable teacher agreement |
| D-8 | Where do evaluation labels come from? | Only from the datasets' annotations (StepVerify teachers, MRBench annotators); no hand labelling | The project has no annotators. Explanation grader: held-out teacher descriptions must not be judged different, other drills' descriptions must be. Profile: MRBench repliers act as tutors, with the profile from human labels as gold |
| D-9 | How is the feedback generator evaluated? | Template v1 (no LLM) is accepted for S1: faithfulness and verdict consistency are regression checks, its verdict errors are the graders' (measured in DM-2, DM-3), and usefulness to a novice is a stated limitation | A template only copies its sources, so DM-5's metrics can't fail; measuring usefulness needs people or a judge that can't be calibrated without hand labels (D-8). Revisit only if the feedback gets generated text |
