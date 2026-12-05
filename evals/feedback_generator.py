"""Eval for feedback_generator (DM-5): faithfulness and verdict consistency, checked deterministically.

Inputs are real: every dev drill with three tutor steps (the teachers' step, a minority teacher's step if any,
a step no teacher chose), and for the teachers' step the explanation grader's saved dev outputs (each held-out
teacher description and the other-drill description, prompt from config). No new LLM calls, no simulated tutors.

- faithfulness: share of claims that match the sources, recomputed here independently of the component:
  step numbers and teacher counts from `teacher_steps`, every quoted text verbatim in the drill or the tutor's
  explanation, the reference solution and answer verbatim                                (target >= 0.90)
- verdict consistency: the feedback states exactly the graders' verdicts (fields and wording)  (target 100%)
Baseline: the template is itself the fixed-template baseline named in DM-5.

    uv run python -m evals.run feedback_generator
"""

from __future__ import annotations

import re
from collections import Counter

from evals.common import PROCESSED, RESULTS, read_jsonl, save_result
from tutor_coach.components import explanation_grader as eg
from tutor_coach.components import feedback_generator as fg
from tutor_coach.components import step_grader as sg
from tutor_coach.llm import CONFIG, model_for
from tutor_coach.taxonomy import StepVerdict

RIGHT, WRONG = "Right step.", "Not the first wrong step."


def tutor_steps(d: dict) -> list[int]:
    acc, votes = d["accepted_step"], set(d["teacher_steps"])
    minority = sorted(s for s in votes if s != acc)[:1]
    free = [s for s in range(len(d["steps"])) if s not in votes]
    free.sort(key=lambda s: (abs(s - acc), s))
    return [acc, *minority, *free[:1]]


def grader_outputs(split: str) -> dict[str, list[tuple[str, eg.Output]]]:
    """Saved explanation-grader outputs per drill: (explanation text, Output)."""
    prompt = CONFIG["prompts"]["explanation_grader"]
    path = RESULTS / "explanation_grader" / f"{_latest(split, prompt)}"
    import json
    res = json.loads(path.read_text())
    refs = {r["item_id"]: r for r in read_jsonl(PROCESSED / f"explanation_refs_{split}.jsonl")}
    out: dict[str, list] = {}
    for p in res["predictions"]:
        o = eg.Output(item_id=p["item_id"], verdict=p["verdict"], rationale=p["rationale"] or "", error=p["error"],
                      model=res["model"], prompt_version=res["prompt_version"])
        out.setdefault(refs[p["item_id"]]["drill_id"], []).append((p["explanation"], o))
    return out


def _latest(split: str, prompt: str) -> str:
    tag = f"_{split}_{prompt.split('/')[1]}_{model_for('explanation_grader')}.json"
    names = sorted(p.name for p in (RESULTS / "explanation_grader").glob(f"*{tag}"))
    if not names:
        raise SystemExit(f"no explanation_grader results for {prompt} on {split}: run that eval first")
    return names[-1]


def cases(drills: list[dict], graded: dict) -> list[fg.Input]:
    out = []
    for d in drills:
        for t in tutor_steps(d):
            step = sg.run(sg.Input(drill=d, tutor_step=t))
            if step.verdict == StepVerdict.correct and d["teacher_descriptions"]:
                out += [fg.Input(drill=d, step=step, tutor_explanation=x, explanation=o) for x, o in graded[d["drill_id"]]]
            else:
                text = d["teacher_descriptions"][0] if d["teacher_descriptions"] else ""
                out.append(fg.Input(drill=d, step=step, tutor_explanation=text))
    return out


def check(inp: fg.Input, out: fg.Output) -> tuple[list[bool], bool]:
    """(claim results, verdict consistent) for one feedback, recomputed from the drill."""
    d, t, text = inp.drill, inp.step.tutor_step, out.text
    acc, votes, n = d["accepted_step"], Counter(d["teacher_steps"]), len(d["teacher_steps"])
    claims = []
    m = re.search(r"You picked step (\d+)", text)
    claims.append(bool(m) and int(m.group(1)) == t)
    m = re.search(r"(\d+) of (\d+) teachers marked step (\d+)", text)
    claims.append(bool(m) and (int(m.group(1)), int(m.group(2)), int(m.group(3))) == (votes[acc], n, acc))
    m = re.search(r"(\d+) of (\d+) teachers also picked step (\d+)", text)
    if m:
        claims.append((int(m.group(1)), int(m.group(2)), int(m.group(3))) == (votes[t], n, t) and t != acc)
    sources = [*d["steps"], *d["teacher_descriptions"], inp.tutor_explanation]
    claims += [q in sources for q in re.findall(r'"(.*)"', text)]
    sol = text.split(f"**{fg.SOLUTION_TITLE}**\n\n", 1)[-1]
    ref = d["reference_solution"].rstrip()
    ref = ref[: -len(d["reference_answer"])].rstrip() if ref.endswith(d["reference_answer"]) and \
        ref.splitlines()[-1].strip() == d["reference_answer"] else ref
    claims.append(sol == ref + f"\nAnswer: {d['reference_answer']}")

    step_ok = t == acc
    expected = (inp.explanation.verdict if step_ok and d["teacher_descriptions"] and inp.explanation else None)
    says = [k for k, v in fg.EXPLANATION_TEXT.items() if v in text]
    consistent = (out.step_verdict == inp.step.verdict and (RIGHT in text) == step_ok and (WRONG in text) != step_ok
                  and out.explanation_verdict == expected
                  and (says == [expected] if expected else (not step_ok or len(says) == 1)))
    if not step_ok:
        consistent &= not says and "Not graded: your explanation is about step" in text
    return claims, consistent


def run(split: str = "dev", **_) -> dict:
    drills = read_jsonl(PROCESSED / f"drills_{split}.jsonl")
    items = cases(drills, grader_outputs(split))
    outs = [fg.run(i) for i in items]
    checks = [check(i, o) for i, o in zip(items, outs, strict=True)]
    claims = [c for cs, _ in checks for c in cs]
    by_state = Counter((o.step_verdict.value, (o.explanation_verdict or o.explanation_not_graded).value) for o in outs)
    result = {
        "component": "feedback_generator",
        "split": split,
        "version": "template/v1",
        "explanation_grader_prompt": CONFIG["prompts"]["explanation_grader"],
        "n_feedbacks": len(outs),
        "n_drills": len(drills),
        "faithfulness": round(sum(claims) / len(claims), 3),
        "n_claims": len(claims),
        "feedbacks_fully_faithful": round(sum(all(cs) for cs, _ in checks) / len(checks), 3),
        "verdict_consistency": round(sum(c for _, c in checks) / len(checks), 3),
        "cases_by_state": {f"{a}/{b}": k for (a, b), k in sorted(by_state.items())},
        "failures": [i.drill["drill_id"] for i, (cs, c) in zip(items, checks, strict=True) if not (all(cs) and c)],
        "example": outs[0].text,
    }
    result["path"] = str(save_result("feedback_generator", split, "template-v1", result))
    return result
