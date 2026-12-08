# tutor-coach

An onboarding assessment for novice maths tutors. Each drill is a word problem and a student's worked solution with a mistake in it; the tutor picks the first wrong step, says what is wrong and writes a reply. Answers are graded against real teachers' annotations (StepVerify) and human-rated tutor replies (MRBench), the tutor gets feedback after each drill, and an expert gets a weakness profile with the evidence behind it.

## Where things are

| What | Where |
|---|---|
| Business goal, scope, success criteria | `docs/01_business_understanding/` |
| Data audit and splits | `docs/02_data_understanding/`, `docs/03_data_preparation/`, `data/processed/SPLITS.md` |
| Architecture diagram, component table, one drill traced end to end | `docs/04_modeling/01_architecture.md` |
| Evaluation results per component, judge calibration, error analysis | `docs/05_evaluation/` |
| How CRISP-DM was applied, with back-loops | `docs/crisp-dm-log.md` |
| Demo run-of-show | `docs/06_deployment/demo_script.md` |
| How the coding agent is steered | `AGENTS.md`, `.claude/skills/` |
| The same, as a slide deck in the app | http://127.0.0.1:8501/presentation |

## Setup

Requires Python 3.11+ and [uv](https://docs.astral.sh/uv/).

```bash
uv sync
```

```bash
cp .env.example .env
```

Then add `ANTHROPIC_API_KEY` to `.env`. The Langfuse keys are optional: local traces are written either way.

## Run the app

```bash
uv run tutor-coach-app
```

Open http://127.0.0.1:8501 (set `PORT` to change it).

- **Assessment** (`/`): enter a name or tutor ID, choose the full assessment (20 drills) or a 5-drill demo run, and answer the drills. Feedback follows each drill; the profile appears after the last one. Answers are saved after every drill: start again with the same name to resume.
- **Expert** (`/expert`): every tutor with their status and top weakness; open a profile to see each weakness's drills, the tutor's answers, the verdicts, and the graders' rationales (shown to experts only).
- **Presentation** (`/presentation`): the project as a slide deck, in the order of the demo: business problem, data with real examples, scope, the system, each component with its recorded data in and out and then how it is measured (data, filter, split, method, score against target), the prototype, all results on one slide, and the coding-agent setup. Move with the arrow keys, space, a swipe, or the rail at the bottom; `#7` in the address opens slide 7. It needs no API key. Components, model ids, prompt versions, results, skills and the CRISP-DM log are read from the repo's own files when the page loads.

Drills come from the dev split only. Answers are stored in `var/tutor_coach.sqlite3` (git-ignored; set `TUTOR_COACH_DB` to use another file).

**LLM calls and cost.** A submitted drill makes up to three calls: the explanation grader and the feedback generator (Claude Haiku) and the reply scorer (Claude Sonnet). One measured drill cost $0.0073, most of it the reply scorer (`docs/04_modeling/01_architecture.md`, walkthrough). Repeated inputs are served from `.cache/llm/`. Without a working API key a drill can't be submitted: the page says grading failed, keeps the tutor's text and saves nothing.

**Tracing.** Each drill is one trace in `.cache/traces/<date>.jsonl` (component, model, prompt version, tokens, cost, latency). With the Langfuse keys set, the same trace is exported to Langfuse as metadata only.

## Deploy

The app runs as one container (`Dockerfile`) with a volume at `/data` for tutor answers and the LLM cache. `fly.toml` deploys it to Fly.io: one machine that stops when idle. The `Deploy` GitHub Actions workflow runs the same deploy on every push to `main` or on demand; it needs the repository secret `FLY_API_TOKEN`.

```bash
fly launch --copy-config --generate-name --no-deploy
```

(Only for a new Fly app; `fly.toml` already names the existing one.)

```bash
fly secrets set ANTHROPIC_API_KEY=<key> TUTOR_COACH_PASSWORD=<shared password>
```

```bash
fly deploy --ha=false
```

`TUTOR_COACH_PASSWORD` puts one shared password (HTTP Basic, any user name) in front of every page; without it anyone with the URL can spend the API key and read the expert pages. `HOST` sets the bind address (`127.0.0.1` by default, `0.0.0.0` in the container). Run a single machine only: answers are in one SQLite file.

## Run the evaluations

Every component has an eval in `evals/`; results are written to `evals/results/<component>/`.

```bash
uv run python -m evals.run drill_selector
```

```bash
uv run python -m evals.run explanation_grader --reviewed
```

Components: `drill_selector`, `step_grader`, `explanation_grader`, `reply_scorer`, `feedback_generator`, `profile_aggregator`. Useful options: `--split dev|test`, `--limit N`, `--prompt <component>/vN`, `--model <id>`, `--effort low|medium|high`. The deterministic components (`drill_selector`, `step_grader`) need no API key. LLM evals re-use `.cache/llm/` when it is present; `.cache/` is not in the repository, so from a clean checkout they call the API and cost money (per-run costs are in `docs/05_evaluation/01_eval_summary.md`). `--split test` first checks the frozen test files against `data/processed/test.sha256` and refuses to run if they differ.

## Rebuild the data

The processed files are in the repository. To rebuild them from `data/raw/` (identical output, fixed seed):

```bash
uv run python scripts/prepare_data.py
```

## Tests and lint

```bash
uv run pytest
```

```bash
uv run ruff check .
```

The tests never call the API (`tests/conftest.py` fails any test that tries).
