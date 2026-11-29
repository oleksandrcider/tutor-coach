## Main objective

The project seeks to develop a tutoring platform that helps expert tutors conduct an initial assessment of their less experienced colleagues to identify their most common failures so experts can focus their guidance and reduce time spent to provide feedback.

## Goals

Develop a system that turns real one-on-one text tutoring on elementary math into an onboarding system.

Each tutoring item represents a conversation ending with a student mistake.

The system should:
- Present novice tutors with a set of unfinished student requests, drills to solve
- Collect tutors' answers and reasoning: why the tutor's view on why the student made a mistake
- Evaluate answers and reasoning against experts provided decisions: error type, remediation strategy (the expert's intention is shown in feedback but not graded — decision D-2 in `03_data_mining_goals.md`)
- Evaluate tutors responses against the given taxonomy
- Provide feedback explaining mistakes and proposing expert answers 
- Aggregate results across drills into a profile, grouping the most common mistakes

## Success criteria

- On simulated tutors, predicted top weakness matches gold in at least 80% of cases
- The system does not penalize tutors for valid alternatives

## Data

Expert judgement is provided by 2 datasets:

### BRIDGE
700 short tutoring chat snippets, each ending with a student's math mistake and the novice tutor's original reply.

The conversations come from a real text-based tutoring program serving 1st to 5th grade students in U.S. Title I schools, with student names masked. Researchers at Stanford collected and annotated the data for a NAACL 2024 paper on modeling expert decision-making in tutoring.

Main properties:
Error type: why the student made the mistake (guess, careless, misinterpret, and others).
Strategy: what the expert chose to do (explain a concept, ask a question, and others).
Intention: why the expert chose the strategy.

### MRBENCH
The dialogs come from two sources, one of them is Bridge. Researchers at MBZUAI built the benchmark for a NAACL 2025 paper, and a version served as the dataset for the BEA 2025 shared task on assessing AI tutors.

Main properties: quality scores for every reply: mistake identification, location, guidance, actionability.


## Risks
### Business risks

#### Assessment validity unknown
Risk: drill scores may not predict how a tutor performs with real students.

Impact: experts focus on the wrong weaknesses.

Mitigation: frame the profile as a starting point for the expert, not a verdict.

#### Over-trust in automated scores
Risk: experts accept profiles without checking.

Impact: wrong judgments about tutors, wasted sessions on wrong concepts.

Mitigation: show tutors' own replies for every weakness, keep the expert as the decision maker.

### Data risks

#### Leakage between datasets
Risk: MRBench reuses BRIDGE dialogs, so the same conversation can end up in both prompt examples or dev data and the test set.

Impact: evaluation scores look better than the system really is.

Mitigation: give every conversation a stable id across both datasets and split by that id; freeze the test set and verify its hash before final runs.

#### One expert decision per item
Risk: BRIDGE records a single expert's error type, strategy and intention, while several answers can be pedagogically valid.

Impact: tutors are penalized for valid alternatives, breaking a success criterion and discouraging novices.

Mitigation: build an explicit valid-alternatives set (strategy equivalence groups, well-rated MRBench replies for the same dialog) and measure the false-penalty rate.

#### Label ambiguity and class imbalance
Risk: some error types and intentions are rare or hard to tell apart (e.g. careless vs. misinterpret), and "other"/"N/A" labels carry little meaning.

Impact: unreliable grading on rare classes; weaknesses tied to rare classes are hard to detect.

Mitigation: report per-class metrics, merge or coarsen classes where the data audit shows overlap, and record each merge in the taxonomy.

#### Simulated tutors are not real tutors
Risk: there is no data on real novice tutors with a known weakness, so the top-weakness target is measured on simulated tutors.

Impact: simulated weaknesses are cleaner than real ones, so the measured accuracy is an optimistic upper bound.

Mitigation: generate simulated answers with a different model than the graders, check that injected weaknesses are really present, include competent personas, and state the limitation in the report.

#### LLM judges disagree with humans
Risk: grading, reply scoring and feedback checks rely on LLM judges whose scores may not match expert judgement.

Impact: wrong verdicts flow into the profile and feedback.

Mitigation: calibrate every judge against MRBench human labels or a hand-labelled sample and report agreement (Cohen's κ); don't report uncalibrated scores as results.

#### Domain and population limits
Risk: data covers grades 1–5 math, English text chat, U.S. Title I schools only.

Impact: the system may not transfer to other subjects, grades, languages or student populations.

Mitigation: keep the scope to elementary math text tutoring and list other settings as out of scope.