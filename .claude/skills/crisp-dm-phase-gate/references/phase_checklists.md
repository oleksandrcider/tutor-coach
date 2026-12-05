# Phase exit checklists

Organised by the official CRISP-DM tasks for each phase (CRISP-DM 1.0 guide). Each task lists what it means for tutor-coach.
Within a vertical slice, check only the items that slice touches; the full checklist must pass before the final report.

## §1 Business understanding

**1.1 Determine business objectives**
- [ ] Business objective stated, including who carries the cost today (`01_business_goals.md`)
- [ ] Business success criteria are measurable: a metric + a threshold (`02_high_level_requirements.md`)

**1.2 Assess situation**
- [ ] Resources: people, time to deadline, compute, LLM API budget and which providers/models are allowed
- [ ] Requirements, assumptions, constraints listed (incl. out of scope)
- [ ] Business and data risks each have impact + mitigation (contingencies)
- [ ] Cost-benefit: rough expert hours saved per novice vs LLM cost per assessment

**1.3 Determine data mining goals**
- [ ] Each business success criterion translated into a data mining task + metric + target (`03_data_mining_goals.md`)
- [ ] Open questions resolved and recorded as decisions

**1.4 Produce project plan**
- [ ] Tools and technologies chosen with reasons: LLM provider/models, framework, tracing, UI, storage (`04_project_plan.md`)
- [ ] Vertical slices defined: what each slice delivers end to end and in which order
- Dated milestones are intentionally not required (decided 2026-11-29); slice order is the schedule.

## §2 Data understanding

**2.1 Collect initial data**
- [ ] StepVerify and MRBench downloaded to `data/raw/`; source, version, license, citation in `SOURCE.md`

**2.2 Describe data**
- [ ] Format, record counts, fields with types and meaning (from the real files, not memory)

**2.3 Explore data**
- [ ] Label distributions: first wrong step, error category, description coverage (StepVerify); MRBench quality dimensions
- [ ] Teacher agreement on step and category where solutions have several annotations (input for the accepted-answer key)
- [ ] Overlap between StepVerify problems and MRBench conversations measured

**2.4 Verify data quality**
- [ ] Quality issues listed with counts and a decision each: missing labels, "Other"/"N/A", very short conversations, annotator disagreement
- [ ] Decision: where every evaluation label comes from (dataset annotations only, D-8)
- Evidence: `docs/02_data_understanding/01_data_report.md` (`data-audit`)

## §3 Data preparation

**3.1 Select data**
- [ ] Which datasets/rows/fields are used, with reasons for inclusion and exclusion

**3.2 Clean data**
- [ ] Every cleaning step is a script in `scripts/`, with row counts before/after

**3.3 Construct data**
- [ ] `data/taxonomy.yaml` derived from the data (incl. agreed class merges)
- [ ] Accepted-answer key per drill built (majority step, teachers' descriptions, reference solution)
- [ ] Gold sets derived from annotations for each judge (e.g. held-out teacher descriptions, other drills' descriptions), dev only

**3.4 Integrate data**
- [ ] StepVerify and MRBench grouped by problem (`group_id`); overlapping problems kept in one split

**3.5 Format data**
- [ ] Processed data matches the component contracts (JSONL, field names from the taxonomy)
- [ ] Re-running from raw reproduces identical hashes
- Evidence: `docs/03_data_preparation/` (`prepare-splits`)

## §4 Modeling

**4.1 Select modeling techniques**
- [ ] Per component: prompted LLM vs deterministic code, model choice, with reasons (cost, latency, quality)

**4.2 Generate test design** — done *before* building
- [ ] Splits by `group_id` (fewshot / dev / test), test frozen with hash
- [ ] Gold set, metric, baseline and target fixed per component (from `03_data_mining_goals.md`)
- [ ] Reference items for every LLM judge built from dataset annotations

**4.3 Build model**
- [ ] Each component built via `add-component`: contract, versioned prompt, tracing, test, eval stub, registry entry
- [ ] Tracing works end to end for one drill

**4.4 Assess model**
- [ ] Technical metrics per component on `dev`, vs baseline (`component-eval`)
- [ ] LLM judges calibrated (`judge-calibration`)
- [ ] Architecture docs in sync (`sync-docs`)

## §5 Evaluation

**5.1 Evaluate results**
- [ ] Final metrics on `test` for every component (hash verified)
- [ ] Business success criteria verdict: top-1 weakness agreement ≥ 80% after ~20 drills on MRBench's repliers (with CI); false-penalty rate on valid alternatives
- [ ] Every below-target metric explained (`error-analysis`)

**5.2 Review process**
- [ ] Anything overlooked? Leakage checks (dev/test, few-shot vs eval items), test-set reuse, uncalibrated judges
- [ ] Back-loops recorded in `docs/crisp-dm-log.md`

**5.3 Determine next steps**
- [ ] Decision: deploy / iterate (which slice or phase) / stop, with reason

## §6 Deployment

**6.1 Plan deployment**
- [ ] App runs locally from README on a clean checkout; how an expert would use it

**6.2 Plan monitoring and maintenance**
- [ ] What to watch if used for real: expert override rate on profiles, judge agreement drift, cost and latency per assessment, taxonomy changes

**6.3 Produce final report**
- [ ] Report with diagrams, business logic in scope, eval results (`report-and-demo`)
- [ ] Demo script for the ≤ 10-min video

**6.4 Review project**
- [ ] Retrospective: what went well, what to improve, including how the coding agent was steered (AGENTS.md, skills, hooks)
