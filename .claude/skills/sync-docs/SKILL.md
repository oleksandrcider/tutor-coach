---
name: sync-docs
description: Use after adding, removing, or changing a tutor-coach component, model, prompt version, or data flow, and before writing the report or recording the demo — keeps the architecture diagram and component table in sync with the code.
---

# Sync architecture docs

Source of truth: `src/tutor_coach/registry.yaml`. Docs are generated from it, never hand-edited out of sync.

## Procedure

1. Read the registry and check it against the code: every component file has an entry and vice versa; prompt versions and model ids match what `run` actually uses. Report mismatches and fix the registry, not the code, unless the code is wrong.
2. Regenerate `docs/04_modeling/01_architecture.md`:
   - **Data-flow diagram** (Mermaid `flowchart LR`): one node per component; LLM-calling components with a distinct shape/class; data stores (datasets, tutor answers DB, profiles) as cylinders; external tools as their own nodes; edges labelled with the data passed (e.g. `TutorAnswer`, `Decision`).
   - **Component table**: name | purpose | input | output | model call (model id) | tool calls | eval file | latest score.
   - **Walkthrough**: one concrete drill item traced from presentation to profile update, showing the actual intermediate outputs at each step (take them from a real trace, not invented).
3. Make sure the diagram renders (valid Mermaid syntax; no special characters unescaped in labels).
4. If the eval summary has newer scores than the table, update the "latest score" column from `docs/05_evaluation/01_eval_summary.md`.

## Rules
- The walkthrough must use real outputs. If there is no trace yet, say so instead of inventing one.
- Keep the diagram readable: ≤ 12 nodes; group helpers into their parent component.
