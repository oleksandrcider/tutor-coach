---
name: add-component
description: Use when creating a new pipeline component or stage in tutor-coach (drill selector, step grader, explanation grader, reply scorer, feedback generator, profile aggregator, or anything new), or when splitting/merging components.
---

# Add a pipeline component (CRISP-DM phase 4)

A component is not done until it has a contract, a prompt file (if it calls an LLM), a test, an eval, and a registry entry. Create all of them in one go.

## Steps

1. **Contract** — `src/tutor_coach/components/<name>.py`:
   - Pydantic `Input` and `Output` models. Labels use enums/literals loaded from `data/taxonomy.yaml`, never free strings.
   - One public function `run(inp: Input) -> Output`. No hidden global state.
   - Output includes `rationale` when the component makes a judgement, so feedback and the expert can see why.
2. **Prompt** (LLM components only) — `prompts/<name>/v1.md`. Never inline prompts in code. The prompt version goes into every output and trace.
   - **v1 is minimal** (AGENTS.md, iterative workflow): one or two sentences stating the task, plus the output labels. No definitions, rules, examples or edge-case handling. Evaluate v1 first; additions come one per version through `error-analysis`, only when a measured failure pattern calls for them.
   - Ask for structured output matching `Output`; validate it; on validation failure retry once, then return an explicit error, never a guess.
   - Read the model id from config, never hard-code it. Don't send `temperature`/`top_p`/`top_k` (current Claude models reject them); cache calls by (model id, prompt version, input hash) for reproducibility.
3. **Trace** — wrap `run` in a tracing span with: component name, prompt version, model id, input id, latency, token counts.
4. **Test** — `tests/components/test_<name>.py`: contract validation, one happy path with a mocked LLM, one malformed-LLM-output case.
5. **Eval stub** — `evals/<name>.py` with metric(s) picked from `.claude/skills/component-eval/references/metrics.md` and an empty gold file `evals/gold/<name>.jsonl`. Then run `component-eval` to fill it.
6. **Registry** — add an entry to `src/tutor_coach/registry.yaml`:

```yaml
- name: explanation_grader
  purpose: judge whether the tutor's explanation describes the same mistake as the teachers
  input: drill (problem, step) + tutor explanation + teachers' descriptions
  output: verdict (same | different) + rationale
  model_call: true        # LLM call?
  tool_calls: []          # external tools / DB
  upstream: [step_grader]
  downstream: [feedback_generator, profile_aggregator]
  eval: evals/explanation_grader.py
```

7. Run `sync-docs` so the diagram and component table pick it up.

## Rules
- Prefer deterministic code over an LLM where the task allows it (aggregation, counting, matching against alternatives). Say in the registry why an LLM is needed when it is used.
- One responsibility per component — if a prompt does two judgements, split it, so each can be evaluated on its own.
