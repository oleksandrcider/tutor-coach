# Data mining goals

Translates the business objective and success criteria from `01_business_goals.md` and `02_high_level_requirements.md` into data mining tasks, each with input, output, data, metric and target.

Targets marked **(required)** come from the requirements; targets marked **(agreed)** were agreed on 2026-11-29; targets first proposed on 2026-11-30 after D-8 were agreed on 2026-12-05 (D-12; see [Decisions](#decisions)).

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
| Reply quality | Doesn't identify the mistake; doesn't point to where it is; gives no useful guidance; reply isn't actionable | MRBench dimensions applied to the tutor's reply to the drill's student (D-10); only a "No" rating counts against the tutor (D-11) |

Exact weakness labels will be fixed in `data/taxonomy.yaml` after data understanding.

A weakness is reported only if it occurs in at least *k* drills and at a rate clearly above the tutor's overall error rate **(agreed: k = 3)**. A tutor with no such pattern gets "no dominant weakness".

## Data mining tasks

| # | Component | Task type | Input → Output | Data | Metric | Target |
|---|---|---|---|---|---|---|
| DM-1 | Drill selector | Stratified sampling (deterministic) | Drill pool → set of ~20 drills | StepVerify | Coverage of error positions (early / middle / late step); every weakness observable | Every weakness can occur ≥ 3 times in a 20-drill assessment **(agreed)** |
| DM-2 | Step grader | Exact match (deterministic) | Tutor's step + teachers' majority step → correct / wrong | StepVerify | Unit tests; share of tutor answers matching a minority teacher's step (reported, since they count as wrong under D-6) | Correct by construction **(agreed)** |
| DM-3 | Explanation grader | LLM judge, binary classification | Problem + step + tutor's explanation + teachers' descriptions → same mistake / different (a wrong, or too vague, explanation is *different*) | StepVerify descriptions (D-8) | False-penalty rate: one majority teacher's description, held out and graded against the other majority teachers' descriptions, judged *different*; detection rate: a description of another drill's mistake (same error category) judged *different* | False-penalty ≤ 10% on the reviewed references (D-15; raw number reported alongside) **(required: valid alternatives; threshold agreed)**; detection ≥ 80% **(agreed, D-12)** |
| DM-4 | Reply scorer | Ordinal classification (LLM judge) | Problem + student's solution (and explanation) + tutor reply → MRBench dimension labels | Calibrated on MRBench human annotations (MathDial part); applied to replies to StepVerify drills, where no labels exist (D-10) | Per dimension: F1 of "No" ("No" vs the other two labels), with its precision and recall; weighted κ (quadratic) and macro-F1 vs a majority-class baseline, reported. The scorer outputs all three labels. The same metrics on the close drill-overlap replies, framed as a drill (D-10 check, see protocols below) | F1 of "No" ≥ 0.7 on each of the four dimensions **(agreed, D-16)**; must beat the majority-class baseline on macro-F1 |
| DM-5 | Feedback generator | Grounded text generation (LLM, D-18) | Drill + tutor answers + verdicts + teachers' step, descriptions and reference solution → feedback text, all of it written by the LLM | StepVerify; replies and their human labels from MRBench dialogues close to a drill | Verdict consistency: a blind reader recovers the verdicts from the text alone and they equal the graders'; faithfulness: share of the text's claims supported by the drill, the annotations and the tutor's answers. Both by LLM judges calibrated on texts with known content (protocol below) | Faithfulness ≥ 0.90; verdict consistency 100% **(agreed; confirmed for generated text, D-18)**. Baseline: template v1, 100% on both by construction (D-9). Whether the verdict is right is the graders' accuracy (DM-2, DM-3, DM-4); usefulness to a novice is not measured |
| DM-6 | Profile aggregator | Aggregation and ranking (deterministic) | All verdicts for a tutor → ranked weaknesses with evidence | MRBench: each of the 8 repliers (expert + 7 LLMs) as a tutor, in 20-reply assessments (D-8) | Top-1 agreement between the profile built from the system's grades and the profile built from the human labels; false-weakness rate (a weakness the human-label profile doesn't have); agreement vs number of drills | Top-1 ≥ 80% after ~20 drills **(required; drill count agreed; measured on MRBench repliers, agreed D-12)**; false-weakness ≤ 20% **(agreed)** |

### Evaluation protocols for S2 (fixed 2026-12-06, before any run)

**Reply scorer (DM-4).** One call per reply; the scorer sees what the annotators saw: the dialogue and the reply. Prompt versions are compared on a fixed iteration subset of 40 dev dialogues × 8 replies = 320 (seeded, none of the 13 dialogues close to a drill), with a paired bootstrap of the F1-of-No difference; F1 of "No" there has a CI of about ±0.07–0.10. The kept version is then confirmed on all dev replies (106 × 8 = 848), which DM-6 needs anyway. Model comparisons use the subset too (decided 2026-12-06, to cut cost and time). MRBench has one label per reply (Q6), so every number is agreement with one annotator, with no human ceiling.

**Drill framing check (D-10).** The 104 replies of the 13 dev dialogues judged *close* to their drill (`evals/gold/reply_drill_overlap_dev.jsonl`) are scored twice with the selected prompt: once with the dialogue, once framed as our drill (problem, numbered steps, the student's explanation). The difference is the cost of the drill framing. Close + partial (256 replies) is reported alongside. These items are never used to tune prompts.

**Profile check (DM-6).** Each of MRBench's 8 repliers acts as a tutor in disjoint 20-reply assessments (`data/processed/profile_assessments_<split>.jsonl`; dev 40, test 32). Per assessment, the profile aggregator runs twice with the same rule: on the human labels (gold) and on the scorer's labels. A reply shows a weakness when its dimension is rated "No" (D-11).
- Top-1 agreement: both profiles have the same top weakness, "none" included.
- False-weakness rate: weaknesses the scorer-based profile reports that the gold profile doesn't, over all weaknesses it reports.
- Agreement vs number of drills: the same on the first 5, 10, 15 and 20 replies of each assessment.
- `margin` is chosen on dev only, by top-1 agreement, from 0, 0.05, 0.10, 0.15, 0.20. It applies to both profiles.
- With 40 dev and 32 test comparisons, the confidence interval on top-1 is wide (about ±12 points on dev and ±14 on test at 80%); it is reported with the result.

**Feedback generator (DM-5, D-18; fixed 2026-12-06, before any run).** One call per drill writes the whole feedback; the graders' verdicts are inputs and the generator does not grade.
- Inputs (dev): every drill × 3 tutor steps (the teachers' step, a minority teacher's step, a step no teacher chose) with the explanation grader's saved outputs, as for template v1; plus the replies of the MRBench dialogues judged *close* to a drill (`evals/gold/reply_drill_overlap_dev.jsonl`), with MRBench's human labels as the reply ratings. Human labels are used so the check doesn't depend on the reply scorer's version.
- Verdict consistency: a judge that sees only the feedback text states the step verdict, the explanation verdict (same / different / not graded) and, per reply dimension, whether the text criticises it. A feedback is consistent when all of these equal the inputs; a reply dimension must be criticised exactly when its rating is "No" (D-11). "Unclear" counts as inconsistent.
- Faithfulness: a judge lists the text's factual claims and marks each supported or unsupported by the sources (drill, teachers' steps and notes, reference solution, the tutor's answers, the graders' verdicts and rationales). Score: supported claims / claims; the share of feedbacks with no unsupported claim is reported with it.
- Judge calibration, without hand labels (D-8): texts whose content is known by construction. Template v1 feedbacks (plus template sentences for the reply ratings) state known verdicts and only supported claims; copies with one injected error (a changed teacher count or step number, another drill's teacher note, a changed answer, an invented claim) contain a known unsupported claim. A judge is used only if, on dev, the verdict reader recovers ≥ 95% of the stated verdicts, and the faithfulness judge flags ≥ 90% of the texts with an injected error and ≤ 10% of the clean ones (acceptance thresholds proposed 2026-12-06). Limit: template text is easier to read than generated prose, so the calibration is optimistic; stated with every result.
- Baseline: template v1. Versions are compared on the same dev items; prompt v1 is the task and the inputs only.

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

Agreed 2026-11-29; D-8 added 2026-11-30; D-9 to D-12 added 2026-12-05; D-13 to D-19 added 2026-12-06.

| # | Question | Decision | Reason |
|---|---|---|---|
| D-1 | Which weakness families does the profile cover? | Diagnosis (find and explain the mistake) and reply quality. Strategy is dropped | No reliable strategy labels: MathDial's teacher moves record one teacher's choice, not what is right |
| D-2 | Is the cause of the student's mistake graded? | No | Teachers who annotated the same solution chose the same error category 30% of the time (κ 0.13); no subset or merge reached usable agreement |
| D-3 | How long is one assessment? | About 20 drills | Each weakness can appear ≥ 3 times; longer is a heavy session for a novice |
| D-4 | Targets | Explanation judge false-penalty ≤ 10% and detection ≥ 80% (agreed D-12); reply scorer κ ≥ 0.6 (replaced by D-16: F1 of "No" ≥ 0.7 on all four dimensions); feedback faithfulness ≥ 0.90; top-1 profile agreement ≥ 80% and false-weakness ≤ 20%; weakness reported after ≥ 3 occurrences | Starting points; any change after the data audit is logged as a CRISP-DM back-loop to phase 1 |
| D-5 | How does a tutor answer? | Three questions: pick the first wrong step from the numbered steps; explain what is wrong in it; write the reply. No labels shown | Picking the step needs no parsing and is graded exactly; the explanation and reply stay in the tutor's own words |
| D-6 | Which step counts as correct? | Only the step most teachers chose | Strictest, simplest key; answers matching a minority teacher count as wrong, and their share is reported |
| D-7 | Data and population | StepVerify for drills, MRBench (MathDial part) for reply quality; scope is multi-step math word problems (about middle-school level); LLM-written student solutions accepted as a limitation | Every drill is diagnosable (problem and full solution visible) and the step has measurable teacher agreement |
| D-8 | Where do evaluation labels come from? | Only from the datasets' annotations (StepVerify teachers, MRBench annotators); no hand labelling | The project has no annotators. Explanation grader: held-out teacher descriptions must not be judged different, other drills' descriptions must be. Profile: MRBench repliers act as tutors, with the profile from human labels as gold |
| D-9 | How is the feedback generator evaluated? | Template v1 (no LLM) is accepted for S1: faithfulness and verdict consistency are regression checks, its verdict errors are the graders' (measured in DM-2, DM-3), and usefulness to a novice is a stated limitation | A template only copies its sources, so DM-5's metrics can't fail; measuring usefulness needs people or a judge that can't be calibrated without hand labels (D-8). Revisit only if the feedback gets generated text |
| D-10 | Where does the reply question come from? | The tutor replies to the student of the same StepVerify drill (one drill type). The reply scorer is calibrated on MRBench's human labels and then applied to those replies | One drill type keeps the assessment simple for a novice. Cost: no human labels exist for replies to StepVerify drills, so the scorer's accuracy there is assumed from MRBench, not measured; MRBench items include a dialogue history that StepVerify drills don't have. Stated as a limitation |
| D-11 | Which reply ratings count as a weakness? | Only "No" on a dimension. "To some extent" counts as acceptable | Strict: a weakness means the reply clearly failed; fewer false weaknesses, and the middle label is where annotators disagree most |
| D-12 | Targets left open after D-8 | Explanation grader detection ≥ 80%; DM-6 top-1 agreement measured on MRBench's 8 repliers as tutors, with the profile from MRBench's human labels as gold | Confirmed by the user before S2 |
| D-13 | Are MRBench labels reviewed before the reply scorer is evaluated? | No up-front filter. Doubtful labels are tagged `gold_ambiguous` in error analysis and reported; κ is always on all labels | A blind check of a reply's labels would be an LLM doing the scorer's own task (circular), and there is no second annotator (Q6). Changes the S2 plan, which said the reference review also applies to MRBench |
| D-14 | Which rule reviews the explanation-grader references? | A stronger model than the grader checks each majority teacher note, blind to the grader's predictions and to the other notes: does it name a concrete error in the marked step that is consistent with the reference solution? Pairs with an invalid note are removed. Raw and reviewed false penalty are reported side by side, with counts and reasons | Targets the invalid pairs S1's error analysis found (vague notes, notes naming no error, notes about another step). Deterministic alternatives (≥ 3 notes, same error category) don't target them, and categories agree only 30% (κ 0.13). Whether the ≤ 10% target applies to the reviewed number is decided after the review (back-loop to phase 1) |
| D-15 | Does the ≤ 10% false-penalty target apply to the raw or the reviewed references? | The reviewed references (D-14). The raw number is always reported next to it, with the counts removed and why | About a quarter of the raw held-out pairs aren't valid "same mistake" pairs, which caps the measurable false penalty near 30% whatever the grader does. Risk: the reviewer and the grader are both LLMs, so the reviewed number may be optimistic; stated with every result |
| D-16 | What is the reply scorer's target? | F1 of "No" ≥ 0.7 on each of the four dimensions; the scorer keeps all three labels. Weighted κ and macro-F1 are reported, not targets | Only "No" becomes a weakness (D-11), and all four dimensions feed the profile (D-1), so each needs a target on what the profile uses. Weighted κ counts a To some extent ↔ No confusion as a near miss, yet that is the line between weakness and no weakness. The old target (κ ≥ 0.6 on identification and guidance only) came from the earlier design with no recorded reason for leaving out location and actionability. 0.7 is a starting point, not derived from data; a miss is logged as a finding, not moved |
| D-17 | How are reply-scorer results reported? | Binary only: "No" vs the other two labels. Per dimension: F1 of "No", precision and recall of "No". Debatable MRBench labels are set aside, and the D-16 target applies to that number. The raw (all-labels) number stays in the results files and gets one line next to it. Weighted κ and 3-label macro-F1 are no longer reported | Only "No" becomes a weakness (D-11). Error analysis found 43% of false "No" and 44% of missed "No" on debatable labels, 0% of correct "No" (v5 · Sonnet sample). Replaces D-13's "no filter" and D-16's reported metrics. Open: how debatable labels are identified at scale. So far it is a rate estimate from Claude reading a sample, and the reader shares a model family with the scorer |
| D-18 | Is the feedback a template or generated text? | Generated: the tutor reads only text written by the LLM (no code-rendered labels, quotes or sections). The graders' verdicts stay structured fields in the output for the profile. Metrics stay DM-5's two: verdict consistency 100% and faithfulness ≥ 0.90, now measured by LLM judges calibrated on texts with known content. Replaces D-9; template v1 stays as the baseline | User decision 2026-12-06: a template can state a verdict but can't explain how the tutor's answer differs from the teachers'. Cost: both metrics can now fail and depend on judges whose calibration uses constructed texts (optimistic); a wrong grader verdict gets a fluent justification; usefulness to a novice is still unmeasured |
| D-19 | Budget for the remaining paid runs | LLM budget raised from ≤ $30 to ≤ $35. No Batch API: runs go through the normal cached calls | User decision 2026-12-06: about $21.90 spent. The remaining runs (DM-6 dev scoring ~$4.90, D-10 check ~$0.60, test label review ~$12.40, test scoring ~$4.60) cost about $22.50 at list price, so the test runs still don't fit under $35; they wait for a decision |
