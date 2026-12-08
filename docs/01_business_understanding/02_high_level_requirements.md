## Main objective

The project seeks to develop a tutoring platform that helps expert tutors conduct an initial assessment of their less experienced colleagues to identify their most common failures so experts can focus their guidance and reduce time spent to provide feedback.

## Goals

Develop a system that turns one-on-one tutoring on multi-step math word problems into an onboarding assessment.

Each drill is a word problem and a student's worked solution, step by step, that contains a mistake.

![tutor-coach at a glance](figures/system_overview.svg)

The system should:
- Present novice tutors with a set of drills
- Collect the tutor's answers: which step is the first wrong one, what exactly is wrong in it, and the reply they would send the student
- Evaluate the step against the step teachers agreed on, the explanation against the teachers' descriptions of the mistake, and the reply on reply-quality dimensions rated by humans (MRBench)
- Provide feedback explaining the tutor's mistakes, with the correct step, the teacher's description and the reference solution
- Aggregate results across drills into a profile, grouping the most common weaknesses

The assessment does not grade *why* the student made the mistake (its cause) or the tutor's remediation strategy: teachers don't agree on either in the available data (decisions D-2 and D-1 in `03_data_mining_goals.md`).

## Success criteria

- On real tutors' answers (MRBench's repliers, 20-reply assessments), the profile built from the system's grades gives each weakness the same flag (needs work / fine / not enough evidence yet) as the profile built from human labels in at least 80% of cases, and at most 20% of its *needs work* flags are false (D-21, 2026-12-06; *needs work* starts at a rate of 40%, D-23, 2026-12-08; replaces "the top weakness matches in at least 80% of cases")
- The system does not penalize tutors for valid alternatives: an explanation is graded on what it says, not its wording, and a reply on its quality, not on matching one model answer. For the step, only the step most teachers chose counts (D-6)

## Data

Expert judgement is provided by 2 datasets.

### StepVerify
1,002 teacher annotations of 612 student solutions to multi-step math word problems (from GSM8K, roughly middle-school level). Researchers at ETH Zurich released it with an EMNLP 2024 paper on verifying student reasoning before tutoring. The solutions come from MathDial, where real teachers tutored an LLM prompted to act as a student with a typical misconception.

Main properties:
- the problem, a reference solution, and the student's incorrect solution split into steps;
- the first wrong step, marked by a teacher; 235 solutions were marked by 2–8 teachers;
- a short teacher description of the mistake (empty in about 30% of annotations);
- an error category (7 values), which teachers rarely agree on and which is not used for grading;
- a short dialog in which the student explains their solution.

### MRBench
Tutor replies to student mistakes, each rated by human annotators on reply quality: mistake identification, mistake location, providing guidance, actionability. Researchers at MBZUAI built it for a NAACL 2025 paper; a version served as the dataset for the BEA 2025 shared task on assessing AI tutors. Only its MathDial conversations are used.

## Risks
### Business risks

#### Assessment validity unknown
Risk: drill scores may not predict how a tutor performs with real students.

Impact: experts focus on the wrong weaknesses.

Mitigation: frame the profile as a starting point for the expert, not a verdict.

#### Over-trust in automated scores
Risk: experts accept profiles without checking.

Impact: wrong judgments about tutors, wasted sessions on wrong concepts.

Mitigation: show tutors' own answers for every weakness, keep the expert as the decision maker.

### Data risks

#### LLM-written student solutions
Risk: the student solutions were written by an LLM acting as a student, not by children.

Impact: mistakes may be cleaner or more typical than real ones, so drills may be easier or different from real tutoring.

Mitigation: state it as a limitation; keep the real-teacher annotations as the grading key.

#### Teacher disagreement
Risk: teachers marking the same solution pick the same first wrong step 60% of the time (within one step 87%), and the same error category only 30% of the time.

Impact: grading against a single teacher would penalize tutors who found the real mistake.

Mitigation: use only solutions where a majority of teachers chose the same step; don't grade error categories; report agreement.

#### Missing teacher descriptions
Risk: about 30% of annotations have no description of the mistake.

Impact: explanations can't be graded on those drills.

Mitigation: prefer drills with at least one description; the step is still graded on the rest.

#### Leakage between datasets and splits
Risk: some StepVerify problems also appear inside MRBench conversations, and a solution can carry several annotations.

Impact: evaluation scores look better than the system really is.

Mitigation: split by problem, so all annotations and MRBench copies of a problem land in the same split; freeze the test set and verify its hash before final runs.

#### Small drill pool
Risk: only solutions with a majority-agreed step qualify (about 160).

Impact: assessments reuse many of the same drills, and the dev and test splits are small.

Mitigation: report confidence intervals; an assessment drawing on a shared pool is normal for onboarding.

#### No novice tutors in the data
Risk: neither dataset has novice tutors with a known weakness. The profile check uses MRBench's repliers (one expert, seven LLMs) as tutors, which covers only reply weaknesses.

Impact: the diagnosis part of the profile is not checked end to end, and LLM repliers make different mistakes than novices.

Mitigation: build the diagnosis profile deterministically from graders whose accuracy is measured; test the aggregator; state the limitation in the report.

#### LLM judges disagree with humans
Risk: explanation grading, reply scoring and feedback checks rely on LLM judges whose scores may not match human judgement. MRBench has one label per reply, so how much humans agree with each other is unknown.

Impact: wrong verdicts flow into the profile and feedback.

Mitigation: check every judge against the datasets' human annotations (MRBench labels; StepVerify teachers' descriptions) and report agreement; don't report unchecked scores as results.

#### Domain and population limits
Risk: data covers English multi-step math word problems; reply-quality labels come from MathDial conversations, not from StepVerify drills.

Impact: the system may not transfer to other subjects, grades, languages or student populations, and the reply scorer is applied to drills slightly different from those it was calibrated on.

Mitigation: keep the scope to math word problems in English text tutoring; list other settings as out of scope.
