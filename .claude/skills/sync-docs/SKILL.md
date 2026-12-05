---
name: sync-docs
description: Use after adding, removing, or changing a tutor-coach component, model, prompt version, or data flow, and before writing the report or recording the demo — keeps the architecture diagram and component table in sync with the code.
---

# Sync architecture docs

Source of truth: `src/tutor_coach/registry.yaml`. Docs are generated from it, never hand-edited out of sync.

## Procedure

1. Read the registry and check it against the code: every component file has an entry and vice versa; prompt versions and model ids match what `run` actually uses. Report mismatches and fix the registry, not the code, unless the code is wrong.
2. Regenerate `docs/04_modeling/01_architecture.md`:
   - **Overview diagram** (D2 → SVG, `docs/04_modeling/figures/architecture.d2` + `.svg`, embedded at the top). Its only job is understanding the system at a glance:
     - people (novice tutor, expert) as `shape: person`; the system's steps as ≤ 6 boxes in plain verbs ("Grade the answers", not `error_grader`); grouped steps go inside one container
     - colour carries the one distinction that matters: AI (LLM) steps get a blue border, plain code stays grey; say it in a one-line legend
     - at most one data store; no file names, field names, model ids or eval numbers (those belong in the table)
     - label only the 2–3 edges a newcomer needs ("answers", "where to focus"); feedback back to the tutor as a dashed edge
     - render: `d2 --layout elk --theme 0 --pad 40 architecture.d2 architecture.svg`; check the SVG visually before committing
     - template: `docs/01_business_understanding/figures/system_overview.d2`
   - **Component table**: name | purpose | input | output | model call (model id) | tool calls | eval file | latest score.
   - **Walkthrough**: one concrete drill item traced from presentation to profile update, showing the actual intermediate outputs at each step (take them from a real trace, not invented).
3. Make sure the diagram renders (`d2` exits with "success") and looks right in the SVG; re-render after every change to the `.d2` source.
4. If the eval summary has newer scores than the table, update the "latest score" column from `docs/05_evaluation/01_eval_summary.md`.

## Rules
- The walkthrough must use real outputs. If there is no trace yet, say so instead of inventing one.
- Keep the overview to ≤ 8 shapes in total (people + boxes + data store). Detail goes into the component table, never into the diagram.
