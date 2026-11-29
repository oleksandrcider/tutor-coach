---
name: crisp-dm-phase-gate
description: Use when starting, finishing, or revisiting a CRISP-DM phase in tutor-coach (business understanding, data understanding, data preparation, modeling, evaluation, deployment), when the user asks "are we ready to move on", "what phase are we in", or when an evaluation result forces going back to an earlier phase.
---

# CRISP-DM phase gate

Every phase lives in `docs/0N_<phase>/` and every move between phases is logged.
The log is the evidence for the report's CRISP-DM section, so never skip it.

## Vertical slices, not waterfall

Phases 1 and 2 (data understanding of both datasets) are done once for the whole project. After that, work goes in **vertical slices** defined in `docs/01_business_understanding/04_project_plan.md`: each slice runs phases 3→5 end to end for a thin piece of the system, going back to phase 2 when it needs more data understanding.
Slices: S1 = diagnosis only (drill → reasoning parser → grader → feedback → profile); S2 adds strategy + valid alternatives; S3 adds reply quality from MRBench.
Gate each slice against only the checklist items it touches. The full checklist must pass before the final report (phase 6).

| # | Folder | Exit criteria file |
|---|---|---|
| 1 | `docs/01_business_understanding/` | see references/phase_checklists.md §1 |
| 2 | `docs/02_data_understanding/` | §2 |
| 3 | `docs/03_data_preparation/` | §3 |
| 4 | `docs/04_modeling/` | §4 |
| 5 | `docs/05_evaluation/` | §5 |
| 6 | `docs/06_deployment/` | §6 |

## Procedure

1. Identify the current slice and phase from `docs/crisp-dm-log.md` (create it if missing, header: `# CRISP-DM log`).
2. Read every file in the current phase folder. Treat an empty file as **not done**.
3. Check each exit criterion in `references/phase_checklists.md` for that phase. For each: `PASS` with the file/line that proves it, or `FAIL` with what is missing.
4. If any `FAIL`: list the gaps and stop. Do not start the next phase's work. Offer to draft the missing piece, but the user owns business decisions (goals, success criteria, scope) — draft, never silently decide.
5. If all `PASS`: append an entry to `docs/crisp-dm-log.md`:

```markdown
## <YYYY-MM-DD> — Slice S: Phase N → N+1     (phase 1: "Project: Phase 1 → 2")
- Exit criteria: all passed (list the evidence files)
- Key decisions: <1–3 bullets>
- Open risks carried forward: <bullets or "none">
```

6. **Going backwards is normal.** When evaluation shows a problem whose fix belongs to an earlier phase (bad labels → data prep, wrong success metric → business understanding), log it the same way as `Phase 5 → 3` with the triggering metric and number. These back-loops are the most valuable part of the CRISP-DM story — record them.

## Rules
- Success criteria in `02_high_level_requirements.md` are the contract. If a later phase wants to change them, log it as a back-loop to phase 1, don't edit them quietly.
- Keep the log terse: facts, numbers, file paths. No prose padding. Document enough to defend each decision, not more.
