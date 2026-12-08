"""Eval for feedback_generator (DM-5): verdict consistency and faithfulness.

Inputs are real (protocol in docs/01_business_understanding/03_data_mining_goals.md):
- every dev drill with three tutor steps (the teachers' step, a minority teacher's step if any, a step no teacher
  chose), and for the teachers' step the explanation grader's saved dev outputs (prompt and effort from config);
- the replies of the MRBench dialogues judged close to a drill, with MRBench's human labels as the reply ratings.

LLM version (feedback_generator/vN, D-18), judged by evals/feedback_judges.py:
- verdict consistency: a reader that sees only the text recovers the step verdict, the explanation verdict and
  which reply dimensions are criticised; all must equal the inputs                          (target 100%)
- faithfulness: supported claims / claims, against the generator's own sources              (target >= 0.90)
Template v1 (the baseline): both hold by construction and are recomputed deterministically here (`check`).

    uv run python -m evals.run feedback_generator                      # LLM version from config
    uv run python -m evals.run feedback_generator --prompt template/v1 # baseline
    uv run python -m evals.run feedback_generator --limit 30           # seeded pilot
"""

from __future__ import annotations

import json
import random
import re
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

from evals import feedback_judges as fj
from evals.common import GOLD, PROCESSED, RESULTS, SEED, bootstrap_ci, read_jsonl, save_result
from tutor_coach.components import explanation_grader as eg
from tutor_coach.components import feedback_generator as fg
from tutor_coach.components import reply_scorer as rs
from tutor_coach.components import step_grader as sg
from tutor_coach.llm import CONFIG, model_for
from tutor_coach.taxonomy import REPLY_DIMENSIONS, StepVerdict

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
    res = json.loads(path.read_text())
    refs = {r["item_id"]: r for r in read_jsonl(PROCESSED / f"explanation_refs_{split}.jsonl")}
    out: dict[str, list] = {}
    for p in res["predictions"]:
        o = eg.Output(item_id=p["item_id"], verdict=p["verdict"], rationale=p["rationale"] or "", error=p["error"],
                      model=res["model"], prompt_version=res["prompt_version"])
        out.setdefault(refs[p["item_id"]]["drill_id"], []).append((p["explanation"], o))
    return out


def _latest(split: str, prompt: str) -> str:
    effort = CONFIG.get("effort", {}).get("explanation_grader", "low")
    tag = (f"_{split}_{prompt.split('/')[1]}_{model_for('explanation_grader')}"
           + ("" if effort == "low" else f"_{effort}") + ".json")
    names = sorted(p.name for p in (RESULTS / "explanation_grader").glob(f"*{tag}"))
    if not names:
        raise SystemExit(f"no explanation_grader results for {prompt} on {split}: run that eval first")
    return names[-1]


def explained(d: dict, step: sg.Output, graded: dict, k: int = 0) -> tuple[str, eg.Output | None]:
    """A tutor explanation for this step: a graded one when the step is the teachers', else an ungraded note."""
    if step.verdict == StepVerdict.correct and d["teacher_descriptions"]:
        return graded[d["drill_id"]][k % len(graded[d["drill_id"]])]
    return (d["teacher_descriptions"][0] if d["teacher_descriptions"] else ""), None


def cases(drills: list[dict], graded: dict) -> list[fg.Input]:
    out = []
    for d in drills:
        for t in tutor_steps(d):
            step = sg.run(sg.Input(drill=d, tutor_step=t))
            if step.verdict == StepVerdict.correct and d["teacher_descriptions"]:
                out += [fg.Input(drill=d, step=step, tutor_explanation=x, explanation=o) for x, o in graded[d["drill_id"]]]
            else:
                out.append(fg.Input(drill=d, step=step, tutor_explanation=explained(d, step, graded)[0]))
    return out


def reply_cases(drills: list[dict], graded: dict, split: str) -> list[fg.Input]:
    """Real replies with MRBench's human labels: the 8 replies of each dialogue judged close to a drill.
    The tutor's step cycles over the three options so replies meet every step / explanation state."""
    by_id = {d["drill_id"]: d for d in drills}
    replies = {r["item_id"]: r for r in read_jsonl(PROCESSED / f"replies_{split}.jsonl")}
    path = GOLD / f"reply_drill_overlap_{split}.jsonl"
    close = [g for g in (read_jsonl(path) if path.exists() else []) if g["dialogue_state"] == "close"]
    out = []
    for g in close:
        d = by_id.get(g["drill_id"])
        if d is None:
            continue
        options = tutor_steps(d)
        for k, r in enumerate(replies[g["item_id"]]["responses"]):
            step = sg.run(sg.Input(drill=d, tutor_step=options[k % len(options)]))
            text, grade = explained(d, step, graded, k)
            rating = rs.Output(item_id=f"{g['item_id']}#{r['tutor']}", labels=r["labels"], rationale="",
                               model="mrbench-human", prompt_version="gold")
            out.append(fg.Input(drill=d, step=step, tutor_explanation=text, explanation=grade,
                                tutor_reply=r["response"], reply=rating))
    return out


def all_cases(split: str) -> list[fg.Input]:
    drills = read_jsonl(PROCESSED / f"drills_{split}.jsonl")
    graded = grader_outputs(split)
    return cases(drills, graded) + reply_cases(drills, graded, split)


def state(inp: fg.Input) -> str:
    e = fj.expected_reading(inp)
    reply = "no reply" if inp.reply is None else f"reply {sum(e[d] for d in REPLY_DIMENSIONS)} No"
    return f"{e['step']}/{e['explanation']}/{reply}"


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


def run_template(split: str = "dev") -> dict:
    drills = read_jsonl(PROCESSED / f"drills_{split}.jsonl")
    items = cases(drills, grader_outputs(split))
    outs = [fg.run_template(i) for i in items]
    checks = [check(i, o) for i, o in zip(items, outs, strict=True)]
    claims = [c for cs, _ in checks for c in cs]
    by_state = Counter((o.step_verdict.value, (o.explanation_verdict or o.explanation_not_graded).value) for o in outs)
    result = {
        "component": "feedback_generator",
        "split": split,
        "version": fg.TEMPLATE,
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


def mismatches(expected: dict, read: dict) -> list[str]:
    return [k for k, v in expected.items() if read.get(k) != v]


def run(split: str = "dev", model: str | None = None, limit: int | None = None, workers: int = 6,
        prompt: str | None = None, effort: str | None = None, **_) -> dict:
    version = prompt or CONFIG["prompts"]["feedback_generator_llm"]
    if version == fg.TEMPLATE:
        return run_template(split)
    model = model or model_for("feedback_generator")
    items = all_cases(split)
    if limit:
        items = random.Random(SEED).sample(items, min(limit, len(items)))

    def one(job: tuple[int, fg.Input]) -> dict:
        k, inp = job
        out = fg.run(inp, version=version, model=model, effort=effort)
        row = {"case": k, "drill_id": out.drill_id, "state": state(inp), "expected": fj.expected_reading(inp),
               "text": out.text, "error": out.error, "cost_usd": out.cost_usd}
        if out.error:
            return row
        read = fj.read_verdicts(f"{out.drill_id}#{k}", out.text)
        judged = fj.judge_claims(f"{out.drill_id}#{k}", fg.message(inp), out.text)
        row["cost_usd"] += read["cost_usd"] + judged["cost_usd"]
        return row | {"read": {k2: v for k2, v in read.items() if k2 != "cost_usd"},
                      "mismatch": mismatches(row["expected"], read), "claims": judged["claims"],
                      "judge_error": read["error"] or judged["error"]}

    with ThreadPoolExecutor(max_workers=workers) as pool:
        rows = list(pool.map(one, enumerate(items)))
    ok = [r for r in rows if not r["error"] and not r["judge_error"]]
    consistent = [not r["mismatch"] for r in ok]
    support = [c["support"] == "supported" for r in ok for c in r["claims"]]
    per_feedback = [[c["support"] == "supported" for c in r["claims"]] for r in ok]
    rate = lambda xs: round(sum(xs) / len(xs), 3) if xs else None
    faith = lambda rs_: sum(sum(x) for x in rs_) / max(1, sum(len(x) for x in rs_))
    by_state: dict[str, list[bool]] = {}
    for r, c in zip(ok, consistent, strict=True):
        by_state.setdefault(r["state"].rsplit("/", 1)[0], []).append(c)
    result = {
        "component": "feedback_generator",
        "split": split,
        "version": version,
        "model": model,
        "effort": effort or CONFIG.get("effort", {}).get("feedback_generator", "low"),
        "judges": {r_: {"model": model_for(r_), "prompt": CONFIG["prompts"][r_]}
                   for r_ in ("feedback_verdict_reader", "feedback_faithfulness_judge")},
        "explanation_grader_prompt": CONFIG["prompts"]["explanation_grader"],
        "n_feedbacks": len(rows),
        "n_with_reply": sum(i.reply is not None for i in items),
        "errors": sum(bool(r["error"]) for r in rows),
        "judge_errors": sum(bool(r.get("judge_error")) for r in rows),
        "verdict_consistency": rate(consistent),
        "verdict_consistency_ci95": bootstrap_ci(rate, consistent) if consistent else None,
        "mismatch_by_field": dict(Counter(f for r in ok for f in r["mismatch"])),
        "consistency_by_state": {k: [sum(v), len(v)] for k, v in sorted(by_state.items())},
        "faithfulness": rate(support),
        "faithfulness_ci95": bootstrap_ci(lambda s: round(faith(s), 3), per_feedback) if per_feedback else None,
        "n_claims": len(support),
        "feedbacks_fully_faithful": rate([all(x) for x in per_feedback]),
        "words_median": sorted(len(r["text"].split()) for r in ok)[len(ok) // 2] if ok else None,
        "baseline_template_v1": {"verdict_consistency": 1.0, "faithfulness": 1.0, "note": "by construction (D-9)"},
        "cost_usd": round(sum(r["cost_usd"] for r in rows), 4),
        "predictions": rows,
    }
    tag = (f"{version.split('/')[1]}_{model}" + ("" if result["effort"] == "low" else f"_{result['effort']}")
           + (f"_reader-{reader}" if (reader := model_for("feedback_verdict_reader")) != "claude-haiku-5-5" else "")
           + (f"_pilot{limit}" if limit else ""))
    result["path"] = str(save_result("feedback_generator", split, tag, result))
    return result
