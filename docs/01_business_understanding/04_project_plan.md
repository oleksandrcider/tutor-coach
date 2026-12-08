# Situation assessment and project plan

Covers CRISP-DM tasks 1.2 *Assess situation* and 1.4 *Produce project plan*. Agreed 2026-11-29.

## 1.2 Assess situation

### Resources

| Resource | Available |
|---|---|
| People | One developer (student), with an AI coding assistant (Claude Code) steered by `AGENTS.md` and the skills in `.claude/skills/` |
| LLM | Anthropic API, small budget (target ≤ $100 for the whole project; raised from $30 to $35, $50, $80, then $100, on 2026-12-06, D-19) |
| Compute | Laptop; no GPU needed (prompted models only, no fine-tuning) |
| Data | StepVerify and MRBench (public research datasets) |
| Experts | None available — expert judgement comes from dataset annotations (StepVerify teachers, MRBench annotators); no hand labelling (D-8) |

### Requirements, assumptions, constraints

- Requirements and scope: `02_high_level_requirements.md`; data mining tasks, targets and out-of-scope list: `03_data_mining_goals.md`.
- Assumptions: dataset annotations stand in for the business's experts; LLM-written student solutions stand in for real students; MRBench's repliers stand in for novice tutors when checking profiles.
- Constraints: must run locally; LLM spend within budget; only Anthropic models; no hand labelling (D-8).

### Risks and contingencies

Business and data risks with mitigations: `02_high_level_requirements.md` → Risks. Project risks:

| Risk | Contingency |
|---|---|
| LLM costs exceed budget during evals | Cache every call by (prompt version, input hash); use the Batch API (50% cheaper) for eval runs; iterate on small dev samples; choose cheaper models where dev results allow |
| Time runs out before both slices are done | Slices are ordered by value; slice 2 (reply quality) can be cut and listed as future work without breaking slice 1, but the profile check (DM-6) then stays unmeasured |
| Dataset access or format differs from expectations | Data audit is the first task; plan adjusts after it (CRISP-DM back-loop) |

### Cost-benefit

**LLM cost per assessment** (20 drills, ~3 LLM calls per drill: explanation grader, reply scorer, feedback generator; assumed ~3k input and ~0.8k output tokens per call, before caching):

| Model | $/1M input | $/1M output | ≈ cost per call | ≈ cost per assessment |
|---|---|---|---|---|
| Claude Haiku 5.5 (`claude-haiku-5-5`) | 0.10 | 0.50 | $0.0007 | $0.04 |
| Claude Sonnet 5.5 (`claude-sonnet-5-5`) | 2.00 | 10.00 | $0.014 | $0.84 |
| Claude Opus 5.5 (`claude-opus-5-5`) | 4.00 | 20.00 | $0.028 | $1.70 |

Prices from Anthropic's published API rates (checked 2026-11-29). Token counts are estimates; they get replaced with measured numbers from Langfuse traces in slice 1.

**Expert time saved** (illustrative assumptions, to be replaced with real figures if available): if an expert spends ~4 hours assessing a new tutor through case-study sessions and the profile cuts that to ~1 hour of review, 3 expert hours are saved per novice. At ~$40/hour that is ~$120 per novice, against $0.04–$1.70 of LLM cost. Benefit is dominated by expert time, not model cost, so model choice should be driven by accuracy first.

**Eval cost is the real budget constraint.** Judges are scored on every dev item: e.g. the reply scorer on 848 dev replies ≈ $24 on Opus 5.5, ≈ $12 on Sonnet 5.5, ≈ $0.6 on Haiku 5.5 per full run (halved with the Batch API). Hence: iterate on small dev samples, cache aggressively, and pick each component's model by a measured comparison (below).

## 1.4 Produce project plan

### Tools and technologies

| Need | Choice | Why |
|---|---|---|
| Language / env | Python 3.11+, `uv` | Standard for NLP work; fast reproducible environments |
| LLM access | Anthropic Python SDK, structured outputs parsed into pydantic models | Direct calls keep each component explicit and easy to explain; outputs validated against the component contract |
| Orchestration | Plain Python pipeline (no agent framework) | The flow is fixed and code-controlled (drill → grade step → grade explanation → score reply → feedback → profile); an agent loop adds cost and makes evaluation harder |
| Model per component | Decided in phase 4.1 by comparing Haiku 5.5 / Sonnet 5.5 / Opus 5.5 on ~30 dev items per component, choosing the cheapest model that meets the target | Cost-benefit above: accuracy first, but eval budget is limited |
| Tracing | Langfuse (Cloud, free tier), plus local JSON lines | Traces per drill with prompt version, model, tokens and cost; eval scores in the same UI; shown in the demo. `src/tutor_coach/tracing.py` exports to Langfuse when `LANGFUSE_PUBLIC_KEY`/`LANGFUSE_SECRET_KEY` are set, metadata only by default; local traces always work |
| UI | FastAPI with server-rendered Jinja2 templates (planned as Streamlit; changed 2026-12-05) | Every request calls `tutor_coach.pipeline` in-process, forms work without a client framework, and FastAPI's TestClient covers the flow in pytest (`PRODUCT.md` → Stack) |
| Storage | SQLite (tutor answers, verdicts, profiles); JSONL for datasets and gold sets | Zero setup, runs locally |
| Metrics | scikit-learn (P/R/F1, Cohen's κ), bootstrap CIs in numpy | Standard, citable implementations |
| Quality | pytest, ruff | Required by `AGENTS.md` "before saying done" |
| Diagrams | D2, rendered to SVG | Cleaner layout than Mermaid for a glanceable overview (≤ 8 shapes, plain verbs); text source stays in the repo and the SVG goes into the report and video; rules in the `sync-docs` skill |

### Vertical slices

Phase 2 (data understanding) is done once for both datasets up front, since every slice uses them. Each slice then runs phases 3 → 5 end to end and is logged with `crisp-dm-phase-gate`.

| Slice | Delivers end to end | Components touched | Done when |
|---|---|---|---|
| S1 — Find and explain the mistake | Tutor answers a drill → step graded vs the teachers' majority step → explanation judged vs teachers' descriptions → feedback → profile shows diagnosis weaknesses | drill selector, step grader, explanation grader (+ judge calibration), feedback generator, profile aggregator | Each component evaluated on dev; step and explanation graders checked on the teachers' annotations; aggregator unit-tested |
| S2 — Reply quality | Tutor reply scored on MRBench dimensions; reply-quality weaknesses in the profile | reply scorer (+ judge calibration vs MRBench), feedback generator, profile aggregator | Reply scorer κ measured; top-1 weakness measured on MRBench's repliers (DM-6); profile covers both families |
| Final | Frozen test-set evaluation, report, demo | all | Phase 5 and 6 checklists pass |

**Planned for S2: review of the explanation-grader references (decided 2026-12-05).** S1's error analysis found that about a quarter of the held-out pairs aren't valid "same mistake" pairs: one teacher's note is vague, names no mistake, describes another step's error or has a wrong word (`docs/05_evaluation/03_error_analysis.md`). That caps the measurable false penalty near 30% whatever the grader does. In S2, before the final test run:
- Pick the review rule up front and apply it to every reference item, blind to the grader's predictions (dropping only the grader's failures would inflate the score). Candidates, all without hand labels (D-8): keep only drills with 3 or more majority notes; keep only pairs whose teachers chose the same error category; a blind check of each note against StepVerify's reference solution by a stronger model than the grader.
- Report the raw and the reviewed false penalty side by side, with how many items were removed and why.
- Decide in phase 1 (back-loop) whether the ≤ 10% target applies to the reviewed number.
- ~~The same check applies to the MRBench labels used for the reply scorer.~~ Changed 2026-12-06 (D-13): MRBench labels aren't filtered up front; doubtful labels are tagged in error analysis.
- Rule chosen 2026-12-06 (D-14): a blind check of each teacher note by a stronger model.
