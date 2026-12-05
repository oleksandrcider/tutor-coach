# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Stack

Delegated (brief: "pick whatever web stack can call the existing Python code; Streamlit is optional"). Chosen: FastAPI with server-rendered Jinja2 templates, plain CSS and a little vanilla JS, run by uvicorn from one `uv run` command. Reason: every request calls `tutor_coach.pipeline` in-process, forms work without a client framework, and FastAPI's TestClient covers the flow in pytest. Storage is a local, git-ignored SQLite file.

## Users

- **Novice math tutor** (primary): newly hired, taking an onboarding assessment at a laptop. Works through about 20 drills; in each one reads a word problem and a student's numbered solution steps, picks the first wrong step, says what is wrong in it, and writes the reply they would send the student. After each drill they read feedback; at the end they see their profile.
- **Expert tutor** (secondary): reviews novice tutors' profiles to decide where to focus guidance, and checks the evidence behind each weakness (the tutor's own answers, the verdicts, the explanation grader's rationale).
- Current build is **course-demo first** (confirmed 2026-12-05): graders watch a ≤10-minute demo and try it locally. Real tutors and experts are the story, not yet the users.

## Product Purpose

Turn one-on-one tutoring on multi-step math word problems into an onboarding assessment, so experts spend less time finding a novice's most common failures. Success: the profile's top weakness matches the tutor's real weakness, and every weakness is backed by the tutor's own drill answers (`docs/01_business_understanding/`).

## Positioning

Grading keys come from real teachers' annotations (StepVerify: the step most teachers marked, their descriptions of the mistake), not from a single model answer: the step is graded against the teachers' majority, the explanation on meaning by a calibrated LLM judge. The profile is a starting point for the expert, never a verdict.

## Operating Context

- One assessment = ~20 drills (D-3); a shorter run (e.g. 5) exists for demos. A tutor can leave and resume.
- Per drill the tutor answers three things (D-5): first wrong step (from numbered steps), what is wrong in it, the reply to the student. No labels are shown to the tutor while answering.
- Feedback after each drill: step verdict, explanation verdict (or why it was not graded), the teachers' notes verbatim, the reference solution.
- Step numbers are **0-based everywhere** (confirmed 2026-12-05): the UI shows Step 0, 1, 2… to match the pipeline, feedback text, traces and docs.
- Used at a laptop or desktop (confirmed 2026-12-05); phone width only needs to not break.

## Capabilities and Constraints

- Drills come only from the dev pool (`data/processed/drills_dev.jsonl`, 73 drills); test drills are never shown.
- The reply is stored but not graded until slice S2; the UI leaves room for a reply score later.
- The explanation grader's rationale is shown to the expert only, never to the tutor.
- No logins (out of scope): a tutor identifies by a name/id.
- Dataset text goes nowhere except the Anthropic API; Langfuse gets metadata only.
- Weakness names come from `data/taxonomy.yaml` (diagnosis: `misses_mistake`, `misexplains_mistake`; reply weaknesses arrive in S2).

## Evidence on Hand

- StepVerify drills with real teachers' steps and descriptions (`data/processed/drills_dev.jsonl`).
- Measured grader quality in `docs/05_evaluation/01_eval_summary.md` (e.g. explanation grader false-penalty 30.3%, detection 97.0% on dev).
- No real tutors, testimonials or usage numbers exist; none may be invented. Student solutions were written by an LLM acting as a student.

## Product Principles

1. The teachers are the key: show their words verbatim and say how many agreed.
2. Evidence before judgement: every verdict and weakness links back to what the tutor actually wrote.
3. The expert decides: the profile is a starting point, framed as such.
4. Honest about limits: say when something was not graded and why.
