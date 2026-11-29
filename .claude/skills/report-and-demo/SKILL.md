---
name: report-and-demo
description: Use when assembling the tutor-coach final report (PDF or notebook), writing the README run instructions, or preparing the ≤10-minute demo video script (CRISP-DM deployment phase).
---

# Report and demo (CRISP-DM phase 6)

Run `crisp-dm-phase-gate` for phase 5 first; the report should only describe what the eval summary supports.

## Report — `docs/06_deployment/report.md` (export to PDF)

Assemble from existing docs; don't rewrite content that already exists, link or include it.

1. **Problem & business logic in scope** — from `docs/01_business_understanding/`, plus an explicit out-of-scope list
2. **CRISP-DM application** — phase by phase, from `docs/crisp-dm-log.md`, including back-loops with the metric that triggered them
3. **Data** — sources, audit highlights, splits, simulated tutors and their limitations
4. **Architecture** — diagram + component table + walkthrough from `docs/04_modeling/01_architecture.md`
5. **Evaluation** — eval summary table, judge calibration, success criteria verdict (met / not met, with numbers and CI), error analysis and why scores aren't higher
6. **Agentic development setup** — `AGENTS.md`, the skills in `.claude/skills/` (one line each: what it enforces), hooks, and an honest reflection: what worked, where the agent needed correcting
7. **Limitations & next steps** — including assessment validity and over-trust risks from the requirements

## README
Setup from a clean checkout: requirements, env vars (names only, never values), data download, `prepare_data`, run app, run evals. Test the commands before writing them down.

## Demo script — `docs/06_deployment/demo_script.md`

Timed run-of-show for ≤10 minutes:

| Time | Show | Say |
|---|---|---|
| 0:00–1:00 | business goals doc | problem, scope, success criteria |
| 1:00–2:30 | architecture diagram | components and why each exists |
| 2:30–6:00 | running app + tracing | cases below |
| 6:00–8:30 | eval summary | metrics per component, what's high/low and why |
| 8:30–10:00 | AGENTS.md + skills | how the coding agent was steered |

Demo cases to prepare (pick real items, store their ids in the script):
1. A tutor answer that matches the expert → positive feedback
2. A valid alternative that differs from the expert → not penalized
3. A wrong diagnosis (e.g. calls a careless error a misconception) → feedback with expert answer
4. A tutor profile after several drills → top weakness with the tutor's own replies as evidence
5. A competent simulated tutor → no invented weakness
