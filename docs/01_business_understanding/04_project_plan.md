# Situation assessment and project plan

Covers CRISP-DM tasks 1.2 *Assess situation* and 1.4 *Produce project plan*. Agreed 2026-11-29.

## 1.2 Assess situation

### Resources

| Resource | Available |
|---|---|
| People | One developer (student), with an AI coding assistant (Claude Code) steered by `AGENTS.md` and the skills in `.claude/skills/` |
| Time | 3+ weeks from 2026-11-29 until submission (code, report, ≤ 10-min demo video) |
| LLM | Anthropic API, small budget (target ≤ $30 for the whole project) |
| Compute | Laptop; no GPU needed (prompted models only, no fine-tuning) |
| Data | BRIDGE and MRBench (public research datasets); synthetic simulated tutors |
| Experts | None available — expert judgement comes from dataset annotations; the developer hand-labels small samples for judge calibration |

### Requirements, assumptions, constraints

- Requirements and scope: `02_high_level_requirements.md`; data mining tasks, targets and out-of-scope list: `03_data_mining_goals.md`.
- Assumptions: dataset annotations stand in for the business's experts; simulated tutors stand in for real novices.
- Constraints: must run locally; LLM spend within budget; only Anthropic models, so the "simulator ≠ grader" rule (see risks in `02_high_level_requirements.md`) is met by using a different model tier and a separate prompt, not a different provider — recorded as a limitation.

### Risks and contingencies

Business and data risks with mitigations: `02_high_level_requirements.md` → Risks. Project risks:

| Risk | Contingency |
|---|---|
| LLM costs exceed budget during evals | Cache every call by (prompt version, input hash); use the Batch API (50% cheaper) for eval runs; iterate on small dev samples; choose cheaper models where dev results allow |
| Time runs out before all three slices are done | Slices are ordered by value; slice 3 (reply quality) can be cut and listed as future work without breaking slices 1–2 |
| Dataset access or format differs from expectations | Data audit is the first task; plan adjusts after it (CRISP-DM back-loop) |

### Cost-benefit

**LLM cost per assessment** (20 drills, ~3 LLM calls per drill: reasoning parser, reply scorer, feedback generator; assumed ~3k input and ~0.8k output tokens per call, before caching):

| Model | $/1M input | $/1M output | ≈ cost per call | ≈ cost per assessment |
|---|---|---|---|---|
| Claude Haiku 5.5 (`claude-haiku-5-5`) | 0.10 | 0.50 | $0.0007 | $0.04 |
| Claude Sonnet 5.5 (`claude-sonnet-5-5`) | 2.00 | 10.00 | $0.014 | $0.84 |
| Claude Opus 5.5 (`claude-opus-5-5`) | 4.00 | 20.00 | $0.028 | $1.70 |

Prices from Anthropic's published API rates (checked 2026-11-29). Token counts are estimates; they get replaced with measured numbers from Langfuse traces in slice 1.

**Expert time saved** (illustrative assumptions, to be replaced with real figures if available): if an expert spends ~4 hours assessing a new tutor through case-study sessions and the profile cuts that to ~1 hour of review, 3 expert hours are saved per novice. At ~$40/hour that is ~$120 per novice, against $0.04–$1.70 of LLM cost. Benefit is dominated by expert time, not model cost, so model choice should be driven by accuracy first.

**Eval cost is the real budget constraint.** End-to-end evaluation runs every simulated tutor through the pipeline: e.g. 30 personas × 20 drills × 3 calls = 1,800 calls ≈ $50 on Opus 5.5, ≈ $25 on Sonnet 5.5, ≈ $1.3 on Haiku 5.5 per full run (halved with the Batch API). Hence: iterate on small dev samples, cache aggressively, and pick each component's model by a measured comparison (below).

## 1.4 Produce project plan

### Tools and technologies

| Need | Choice | Why |
|---|---|---|
| Language / env | Python 3.11+, `uv` | Standard for NLP work; fast reproducible environments |
| LLM access | Anthropic Python SDK, structured outputs parsed into pydantic models | Direct calls keep each component explicit and easy to explain; outputs validated against the component contract |
| Orchestration | Plain Python pipeline (no agent framework) | The flow is fixed and code-controlled (drill → parse → grade → score → feedback → profile); an agent loop adds cost and makes evaluation harder |
| Model per component | Decided in phase 4.1 by comparing Haiku 5.5 / Sonnet 5.5 / Opus 5.5 on ~30 dev items per component, choosing the cheapest model that meets the target | Cost-benefit above: accuracy first, but eval budget is limited |
| Simulated tutors | A different model tier than the graders, separate prompt | Reduces a judge recognising its own style (limitation: same provider) |
| Tracing | Langfuse | Traces per drill with prompt version, model, tokens and cost; eval scores in the same UI; shown in the demo |
| UI | Streamlit | Fastest way to build drill, feedback and expert profile pages in Python |
| Storage | SQLite (tutor answers, verdicts, profiles); JSONL for datasets and gold sets | Zero setup, runs locally |
| Metrics | scikit-learn (P/R/F1, Cohen's κ), bootstrap CIs in numpy | Standard, citable implementations |
| Quality | pytest, ruff | Required by `AGENTS.md` "before saying done" |
| Diagrams | Mermaid in Markdown | Renders on GitHub; generated by `sync-docs` |

### Vertical slices

Phase 2 (data understanding) is done once for both datasets up front, since every slice uses them. Each slice then runs phases 3 → 5 end to end and is logged with `crisp-dm-phase-gate`.

| Slice | Delivers end to end | Components touched | Done when |
|---|---|---|---|
| S1 — Diagnosis | Tutor answers a drill → reasoning parsed to error type → graded vs expert → feedback → profile shows diagnosis weaknesses | drill selector, reasoning parser, decision grader (error type), feedback generator, profile aggregator | Each component evaluated on dev; top-1 weakness measured on diagnosis-only simulated tutors |
| S2 — Strategy + valid alternatives | Strategy graded with the valid-alternatives set; strategy weaknesses in the profile | reasoning parser (strategy), decision grader (+ alternatives), profile aggregator | False-penalty rate measured; profile covers two families |
| S3 — Reply quality | Tutor reply scored on MRBench dimensions; reply-quality weaknesses in the profile | reply scorer (+ judge calibration vs MRBench), profile aggregator | Reply scorer κ measured; profile covers all three families |
| Final | Frozen test-set evaluation, report, demo | all | Phase 5 and 6 checklists pass |

