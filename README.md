# tutor-coach

An onboarding assessment for novice maths tutors. Each drill is a word problem and a student's worked solution with a mistake in it; the tutor picks the first wrong step, says what is wrong and writes a reply. Answers are graded against real teachers' annotations (StepVerify), the tutor gets feedback after each drill, and an expert gets a weakness profile with the evidence behind it.

Business context: `docs/01_business_understanding/`. Architecture: `docs/04_modeling/01_architecture.md`. Evaluation: `docs/05_evaluation/01_eval_summary.md`.

## Setup

Requires Python 3.11+ and [uv](https://docs.astral.sh/uv/).

```bash
uv sync
cp .env.example .env    # then add ANTHROPIC_API_KEY; Langfuse keys are optional
```

## Run the app

```bash
uv run tutor-coach-app
```

Open http://127.0.0.1:8501 (set `PORT` to change it).

- **Assessment** (`/`): enter a name or tutor ID, choose the full assessment (20 drills) or a 5-drill demo run, and answer the drills. Feedback follows each drill; the profile appears after the last one. Answers are saved after every drill: start again with the same name to resume.
- **Expert** (`/expert`): every tutor with their status and top weakness; open a profile to see each weakness's drills, the tutor's answers, the verdicts and the explanation grader's rationale (shown to experts only).

Drills come from the dev split only. Answers are stored in `var/tutor_coach.sqlite3` (git-ignored; set `TUTOR_COACH_DB` to use another file). Each drill is one trace in `.cache/traces/`, and in Langfuse (metadata only) when its keys are set. Explanation grading calls Claude Haiku (about $0.0002 per graded drill; repeated answers are served from `.cache/llm/`). Without a working API key, a drill whose explanation needs grading can't be submitted: the page says grading failed, keeps the tutor's text and saves nothing.

## Tests and lint

```bash
uv run pytest
```

```bash
uv run ruff check .
```
