# Human-labelled samples

Real (non-simulated) answers used to calibrate and check components. Never filled in by an LLM.

## `s1_tutor_answers.jsonl` — slice S1 (diagnosis)

38 dev drills — every gradable dev drill that both screen models rated diagnosable from the shown context (data report Q15; `scripts/screen_diagnosable.py`). Rebuilt 2026-11-29 from the earlier 32-item sample (which was unanswered), because many drills can't be diagnosed from 4 turns. If you still can't tell what the student got wrong, tick **"Not enough context"** in the app (`context_sufficient: false`) and skip it — those flags check the screen.


Each line has the drill form (D-5, `src/tutor_coach/drill_form.yaml`) as an ordered `answers` list. Answer as if you were the tutor: fill `answer` for each of the four questions, then set `intended_error_type`.

| Question (`id`) | What to write |
|---|---|
| What did the student get wrong? (`mistake`) | The exact part of the student's answer that is wrong |
| Why do you think they made this mistake? (`why`) | The cause you believe is behind it, in your own words |
| What will you do next, and why that approach? (`next_step`) | Your plan and what you want it to achieve |
| Your reply to the student (`reply`) | Exactly what you would send (1–3 sentences) |
| `intended_error_type` (outside `answers`) | The error type you meant in `why`: `guess`, `misinterpret`, `careless`, `right-idea`, or `unsure` |

Guidance:
- Write the answers naturally, the way a novice tutor would — don't name the label in the `why` text. The reasoning parser must infer it.
- Don't look at the expert labels first (they are in `data/processed/bridge_dev.jsonl`); answer from the conversation only.
- `unsure` is allowed; it's useful to see how the parser handles it.

Used for:
- **Reasoning parser (DM-2):** `intended_error_type` is the gold label for what the parser should extract from the `why` answer.
- **Decision grader:** comparing `intended_error_type` with the expert's acceptable labels gives real examples of correct / contested / wrong diagnoses.
- **Feedback generator (later):** these answers get feedback that is spot-checked by hand.

Label definitions (from the BRIDGE annotation prompt):

| Label | Meaning |
|---|---|
| guess | Student does not seem to understand or guessed the answer |
| misinterpret | Student misinterpreted the question |
| careless | Student made a careless mistake |
| right-idea | Student has the right idea, but is not quite there |

## `feedback_ratings.jsonl` — feedback judge calibration (DM-5)

30 feedback texts (20 from the LLM, 10 from the template, shuffled; which is which is in `feedback_ratings_key.json` — don't open it while rating). Each line has the drill (`input`: conversation, the tutor's answers, parsed error type, verdict, expert diagnoses and replies) and the feedback the tutor would see (`headline` + `feedback`). Fill `ratings`:

| Field | Value | Rate it… |
|---|---|---|
| `verdict_consistent` | `true` / `false` | `false` if the feedback says or implies something different from the verdict (e.g. praises a wrong diagnosis) |
| `faithful` | `true` / `false` | `false` if any claim isn't supported by the conversation, the tutor's answers or the expert diagnosis: wrong math, invented student thinking, misquoting the tutor, criticising something the tutor didn't write |
| `helpful` | `"yes"` / `"partly"` / `"no"` | `yes`: engages with this tutor's own reasoning and this conversation, so the tutor learns something specific; `partly`: correct but generic; `no`: confusing or misleading |

`note` is optional (one line on why). Then run `uv run python -m evals.run feedback_judge`.

## Labeling app

Fill both files in the browser instead of editing JSON by hand:

```bash
uv run streamlit run src/tutor_coach/labeling_app.py
```

Pick the task in the sidebar; it shows progress (labelled / total), a "Next unlabelled" button, prev/next and a jump list. Each item shows the guide above for its file. "Save" rewrites the file atomically (all other fields and the line order kept), so you can stop at any time and resume later. An item counts as labelled only when every required field is filled (all four answers + `intended_error_type`; or all three ratings). The S1 page shows only the conversation, and the feedback page never reads `feedback_ratings_key.json`.
