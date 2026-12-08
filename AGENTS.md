# tutor-coach — agent instructions

Onboarding system for novice math tutors: drills built from student solutions with teacher-marked mistakes (StepVerify) and human-rated tutor replies (MRBench) → graded answers → feedback → a weakness profile for the expert.
Business context and success criteria: `docs/01_business_understanding/`. Read them before proposing design changes.

## Process: CRISP-DM
- Phases 1 (business understanding) and 2 (data understanding of StepVerify + MRBench) once for the project; then work in **vertical slices** from `docs/01_business_understanding/04_project_plan.md`, each running phases 3→5 end to end for a thin piece of the system (going back to 2 when a slice needs more data understanding).
- Each phase's docs live in `docs/0N_<phase>/`; checklists follow the official CRISP-DM tasks.
- Before leaving a phase, or when an eval result sends you back, run the `crisp-dm-phase-gate` skill and log it in `docs/crisp-dm-log.md`.
- Don't write modeling code for a slice while that slice's phase 2–3 deliverables are missing — say what's missing instead.

## Iterative workflow: start simple, add complexity only when measured
- **First version = the simplest thing that could work**, then evaluate it. For an LLM component, `v1` is the task plus the output labels — no definitions, rules, examples or special cases.
- **Add one element per version** (e.g. v2 = label definitions, v3 = a rule, v4 = few-shot examples), re-run the eval on the same dev items after each, and keep the element only if it helps. Never add two things in one step — you can't tell which one mattered.
- **Every step is driven by evidence**: a failure pattern from `error-analysis`, not a guess about what might go wrong. If the simple version already meets the target, stop.
- **Keep the history**: each version stays in `prompts/<component>/vN.md` with its results file, and the iteration table (version → what changed → score → kept?) goes into the component's section of `docs/05_evaluation/01_eval_summary.md`. Same rule for code: a deterministic baseline before anything clever, and simpler models/settings before stronger ones.

## Skills (in `.claude/skills/`) — use them, don't improvise the procedure
| When | Skill |
|---|---|
| Moving between / revisiting phases | `crisp-dm-phase-gate` |
| Exploring StepVerify / MRBench or any dataset | `data-audit` |
| Cleaning, splits, gold sets, valid alternatives | `prepare-splits` |
| New pipeline component | `add-component` |
| Any metric / eval run | `component-eval` |
| Any LLM-as-judge | `judge-calibration` |
| Metric below target | `error-analysis` |
| Component / flow changed | `sync-docs` |
| Report, README, demo video | `report-and-demo` |

## Stack (reasons in `docs/01_business_understanding/04_project_plan.md`)
Python 3.11+ with `uv` · Anthropic Python SDK, structured outputs into pydantic models · plain-Python pipeline, no agent framework · Langfuse tracing · FastAPI + Jinja2 web app (server-rendered; `PRODUCT.md` → Stack) · SQLite + JSONL · scikit-learn metrics · pytest + ruff.
Model per component is chosen in phase 4.1 by measured comparison on dev; don't hard-code a model id outside config. LLM budget target: ≤ $100 total (raised from $30, D-19) — use caching for eval runs (no Batch API, D-19).

## Project layout
```
data/raw/            read-only downloads + SOURCE.md
data/processed/      drills, reply items, splits, test.sha256
data/taxonomy.yaml   single source of truth for label sets
src/tutor_coach/     components/, registry.yaml, app
prompts/<component>/vN.md
evals/               <component>.py, gold/, results/
scripts/             re-runnable data scripts
tests/
docs/0N_<phase>/     CRISP-DM docs; docs/crisp-dm-log.md; docs/06_deployment/demo_script.md
```

## Hard rules
- **No component without an eval.** A component is done only when its eval has run and its row is in `docs/05_evaluation/01_eval_summary.md`.
- **Never tune on `test`.** Iterate on `dev`; verify `data/processed/test.sha256` before final runs.
- **Prompts live in `prompts/`, versioned.** Never edit a released version in place; create `vN+1`. Every output and trace records prompt version + model id.
- **Labels come from `data/taxonomy.yaml`**, never hard-coded strings.
- **Structured LLM output is validated** against the pydantic contract; on failure retry once, then return an explicit error.
- **Deterministic code over LLM** where possible (aggregation, matching, counting).
- Reproducibility comes from caching: every LLM call is cached by (model id, prompt version, input hash) and evals re-use the cache. Don't send `temperature`/`top_p`/`top_k` — current Claude models reject them. Fixed seeds for all sampling done in code.
- Don't invent dataset fields, numbers, or trace outputs — read the data or say it's unknown.

## Before saying a task is done
1. Tests pass (`pytest`).
2. If behaviour changed: the relevant eval was re-run and the summary updated.
3. If a component or flow changed: `sync-docs` was run.
4. Report what was verified and what wasn't.
