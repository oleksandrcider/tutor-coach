# Architecture

Generated from `src/tutor_coach/registry.yaml` with the `sync-docs` skill. All S1 components are built.

![tutor-coach architecture](figures/architecture.svg)

## Components

| Name | Purpose | Input | Output | Model call | Tool calls | Eval | Latest score (dev) |
|---|---|---|---|---|---|---|---|
| drill_selector | Pick one assessment's ~20 drills, stratified by error position, explanation-gradable drills first | Drill pool, tutor seed, drills already seen | Drill ids, per-position counts | none (deterministic) | — | `evals/drill_selector.py` | Coverage 100% (random baseline 83.4%) |
| step_grader | Grade the tutor's first-wrong-step pick against the teachers' majority step (D-6) | Drill, tutor's step index | correct / wrong, distance, minority-teacher flag, rationale | none (deterministic) | — | `evals/step_grader.py` | Consistent with key 100%; real teachers' steps marked correct 87.5% |
| explanation_grader | Judge whether the tutor's explanation describes the same mistake as the teachers | Drill (problem, steps, marked step), explanation, teachers' descriptions | same / different + rationale, or an explicit error | `claude-haiku-5-5`, prompt `explanation_grader/v4` | — | `evals/explanation_grader.py` | False penalty 30.3% (target ≤ 10%, gold-limited); detection 97.0% |
| feedback_generator | After each drill, tell the tutor whether the step and explanation match the teachers, with the teachers' notes and the reference solution | Drill, step verdict, tutor's explanation, explanation verdict (or none) | Sections + markdown text; verdicts; not-graded reason | none (template `template/v1`) | — | `evals/feedback_generator.py` | Faithfulness and verdict consistency 100% by construction (regression checks; quality not measured) |
| profile_aggregator | Turn one tutor's per-drill evidence into ranked weaknesses with the drills behind each, or "none" | Per-drill evidence (from the feedback output), k = 3, margin | Top weakness; per weakness occurrences / opportunities / rate / drill ids; overall rate; rationale | none (deterministic) | — | none yet (unit tests; DM-6 in S2) | not measured |

Each writes a trace span per call (`src/tutor_coach/tracing.py`). `src/tutor_coach/pipeline.py` runs one drill (`run_drill`) or one assessment (`run_assessment`) as a single trace: a parent span with the component spans nested under it, linked by `trace_id` / `parent_id` in the local trace file and nested in Langfuse when its keys are set (verified 2026-12-05: drill → step_grader, explanation_grader as a generation with model, prompt version, tokens and cost, feedback_generator; metadata only, no drill text or tutor answers). The explanation is graded only when the tutor picked the teachers' step and a teacher described the mistake.

## Walkthrough (real runs, 2026-11-30 and 2026-12-05)

1. **Pick drills.** `drill_selector` with seed `walkthrough` on the 73 dev drills returns 20 drills: first 5 / middle 11 / late 4, all 20 with a teacher description, no shortfall. One of them is `d_cb3ade818942` (Sophia's road trip: 100 miles on 4 gallons, a 12-gallon tank; the student multiplies 25 mpg by the 8 gallons left instead of 12).
2. **Grade the step.** Teachers marked steps [0, 2, 2, 2], so the key is step 2. Three possible tutor answers, with the grader's actual output:
   - step 2 → `correct`: "3 of 4 teachers marked step 2 as the first wrong step."
   - step 0 → `wrong`, `matches_minority_teacher: true`, distance −2: "1 teacher(s) also chose step 0, so this is a defensible but minority reading."
   - step 3 → `wrong`, distance +1: "no teacher chose step 3."
3. **Grade the explanation** (`explanation_grader` v4, Haiku; real outputs from the 2026-12-05 dev run, where each teacher's description is graded as if a tutor wrote it):
   - "Needs to multiply by 12 for full tank of gas" → `same`: "the student multiplies the mpg by the remaining 8 gallons instead of the full 12-gallon tank capacity."
   - "misunderstood phrase" → `different`: "only says the student 'misunderstood phrase' without naming any specific error" (the binary rule: names no error).
   - A description from another drill ("fails to add three weeks to 18…") → `different`: "refers to a different problem entirely (James, three weeks, lifting, days)."
4. **Feedback** (`feedback_generator` template/v1, real output). Step 2 with "Needs to multiply by 12 for full tank of gas":
   - Your step: "Right step. You picked step 2; 3 of 4 teachers marked step 2 as the first wrong step."
   - Your explanation: "Your explanation describes the same mistake as the teachers.", then the tutor's text and the teachers' three notes verbatim.
   - Reference solution: StepVerify's solution verbatim, then "Answer: 300".
   - With step 0 instead: "Not the first wrong step. You picked step 0, earlier than the teachers' step; …", "1 of 4 teachers also picked step 0, so your reading is defensible, …", the teachers' step 2 quoted, and "Not graded: your explanation is about step 0, and the teachers described step 2."
5. **Profile** (`profile_aggregator`): a 5-drill demo run through the web app on 2026-12-05 (answers typed by the developer, so a smoke test, not a real tutor). Steps right on 2 of 5 drills; explanations graded on those 2: one *same* (`d_555684e2d552`, Haiku: "The tutor identifies the same error in Step 1: the student should have used a quarter hour … rather than multiplying $250 by 2"), one *different* (`d_d5a38fbd9bb6`). Profile: top weakness *misses_mistake* — "3 of 5 drills (60%), above the overall error rate of 57%"; *misexplains_mistake* 1 of 2, not reported (k = 3). Each drill was one trace (drill → step_grader, explanation_grader, feedback_generator; e.g. `d_555684e2d552`: 1,002 input / 136 output tokens, $0.00017, 1.55 s) and the profile its own `profile_aggregator` trace, all exported to Langfuse as metadata. The unit tests cover larger cases, e.g. 6 wrong steps of 20 and 1 *different* explanation of 14 → *misses_mistake* (30% against an overall 21%).

## Web app (S1 frontend)

`src/tutor_coach/app/` serves the system in the browser: `uv run tutor-coach-app` → http://127.0.0.1:8501. FastAPI with server-rendered Jinja2 templates; no component logic lives in the app.

| Piece | File | What it does |
|---|---|---|
| Storage | `app/store.py` | SQLite (`var/tutor_coach.sqlite3`, git-ignored; `TUTOR_COACH_DB` overrides): `tutors`, `assessments` (drill ids in order, drill_selector output, status, final profile), `answers` (step, explanation, reply), `results` (the full `pipeline.DrillResult` as JSON; `reply_score` empty until S2) |
| Flow | `app/service.py` | Start or resume: an unfinished assessment is resumed, otherwise `drill_selector` picks 20 (or 5 for a demo; `min_per_position` scaled down so 5 means 5) from the **dev pool only**, excluding drills the tutor has seen. Submit: `pipeline.run_drill` (one trace per drill), then answer and result are stored together. Finish: `profile_aggregator.run` over the stored evidence, so no drill is graded twice |
| Pages | `app/web.py`, `app/templates/` | Tutor: start/resume → drill (problem, 0-based numbered steps, student's explanation; pick a step, explain, reply) → feedback (`feedback_generator` sections; the margin marks the teachers' step and the tutor's pick) → profile. Expert: tutor list (status, top weakness) → profile (per-weakness occurrences / opportunities / rate on one 0–100% scale, evidence rows per weakness) → drill evidence (tutor's answer, verdicts, the explanation grader's rationale, model and prompt version). The rationale is rendered on expert pages only |

A grader or network failure on submit stores nothing and returns the form with the tutor's text kept. Tests: `tests/test_app.py` (storage, start / answer / resume / finish → profile, expert pages, rationale hidden from tutors; LLM mocked).
