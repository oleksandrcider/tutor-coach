"""Eval: feedback generator (DM-5, diagnosis part), template baseline vs LLM.

Items: simulated tutor answers (s1_dev_v3) with the selected parser's real output and the grader's verdict,
stratified by verdict (wrong and unclear answers are where feedback matters most).

Metrics (why), scored per feedback by the LLM judge (evals/feedback_judge.py):
- verdict consistency (target 100%, DM-5): feedback must never contradict the verdict the tutor sees.
- faithfulness (target >= 0.90, DM-5): no claim unsupported by the conversation, the tutor's answers or the
  experts' decision. Scored per feedback (stricter than per claim).
- helpfulness yes / partly / no: does it engage with the tutor's own reasoning and this conversation?
  The template is faithful by construction, so the LLM must beat it here to be worth its cost.
Judge scores are "uncalibrated" until `evals.run feedback_judge` has run on the human ratings.
"""

from __future__ import annotations

import json
import random
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

from evals.common import PROCESSED, ROOT, SEED, bootstrap_ci, read_jsonl, save_result, write_jsonl
from evals.feedback_judge import HUMAN_FILE, LABELS, judge
from evals.profile_aggregator import latest_parser_result
from tutor_coach.components import error_grader
from tutor_coach.components import feedback_generator as fg
from tutor_coach.llm import model_for

SIM_RUN = ROOT / "data" / "simulated" / "answers" / "s1_dev_v3.jsonl"
PER_VERDICT = {"correct": 28, "wrong": 28, "unclear": 4}
N_HUMAN = {"llm": 20, "template": 10}


def build_items() -> list[dict]:
    drills = {r["conv_id"]: r for r in read_jsonl(PROCESSED / "bridge_dev.jsonl")}
    parsed = {p["answer_id"]: p for p in json.loads(latest_parser_result().read_text(encoding="utf-8"))["predictions"]}
    items = []
    for s in read_jsonl(SIM_RUN):
        aid = f"{s['persona_id']}:{s['conv_id']}"
        d, p = drills[s["conv_id"]], parsed[aid]
        pred = None if p["pred"] == "error" else p["pred"]
        verdict = error_grader.run(error_grader.Input(conv_id=s["conv_id"], parsed_error_type=pred,
                                                      acceptable_error_types=s["acceptable_error_types"])).verdict
        experts = [fg.ExpertDecision(error_type=a["error_type"], strategy=a["strategy"], intention=a["intention"],
                                     expert_reply=a["expert_reply"]) for a in d["annotations"] if a["error_type_graded"]]
        inp = fg.Input(answer_id=aid, lesson_topic=d["lesson_topic"], history=d["history"],
                       mistake=s["answers"]["mistake"], why=s["answers"]["why"], parsed_error_type=pred,
                       verdict=verdict, experts=experts)
        items.append({"input": inp, "true_type": s["true_type"], "injected": s["injected"]})
    return items


def sample(items: list[dict]) -> list[dict]:
    rng = random.Random(SEED)
    out = []
    for verdict, k in PER_VERDICT.items():
        pool = sorted((i for i in items if i["input"].verdict == verdict), key=lambda i: i["input"].answer_id)
        rng.shuffle(pool)
        out += pool[:k]
    return out


def rate(p: list[bool]) -> dict:
    return {"rate": round(sum(p) / len(p), 3), "ci95": bootstrap_ci(lambda s: sum(s) / len(s), p), "n": len(p)}


def summarize(rows: list[dict]) -> dict:
    ok = [r for r in rows if "judge_error" not in r["judge"]]
    helpful = Counter(r["judge"]["helpful"] for r in ok)
    return {
        "verdict_consistency": rate([r["judge"]["verdict_consistent"] for r in ok]),
        "faithfulness": rate([r["judge"]["faithful"] for r in ok]),
        "helpful_yes": rate([r["judge"]["helpful"] == "yes" for r in ok]),
        "helpful_distribution": {k: helpful.get(k, 0) for k in ("yes", "partly", "no")},
        "by_verdict": {v: {"n": len(g), "faithful": sum(r["judge"]["faithful"] for r in g),
                           "verdict_consistent": sum(r["judge"]["verdict_consistent"] for r in g),
                           "helpful_yes": sum(r["judge"]["helpful"] == "yes" for r in g)}
                       for v in PER_VERDICT if (g := [r for r in ok if r["verdict"] == v])},
        "mean_words": round(sum(len(r["feedback"].split()) for r in rows) / len(rows), 1),
        "generation_errors": sum(r["error"] is not None for r in rows), "judge_errors": len(rows) - len(ok),
        "generation_cost_usd": round(sum(r["cost_usd"] for r in rows), 4),
    }


def write_human_sample(rows: list[dict], items: dict[str, fg.Input]) -> str:
    """Blind, shuffled sample for the user to rate (judge calibration). Written once; never overwritten,
    so the user can rate it while later versions are evaluated."""
    if HUMAN_FILE.exists():
        return "kept (already exists)"
    rng = random.Random(SEED)
    picked = []
    for method, k in N_HUMAN.items():
        pool = [r for r in rows if r["system"] == method]
        picked += rng.sample(pool, k)
    rng.shuffle(picked)
    out, key = [], {}
    for n, r in enumerate(picked, 1):
        rid = f"fb{n:02d}"
        inp = items[r["answer_id"]]
        out.append({"rating_id": rid, "input": inp.model_dump(), "headline": r["headline"], "feedback": r["feedback"],
                    "ratings": dict.fromkeys(LABELS), "note": ""})
        key[rid] = {k: r[k] for k in ("answer_id", "system", "method", "model", "prompt_version")}
    write_jsonl(HUMAN_FILE, out)
    HUMAN_FILE.with_name("feedback_ratings_key.json").write_text(json.dumps(key, indent=2), encoding="utf-8")
    return f"written ({len(out)} items)"


def run(split: str = "dev", model: str | None = None, limit: int | None = None, workers: int = 6,
        prompt: str | None = None, **_) -> dict:
    assert split == "dev", "simulated answers exist for dev only"
    model = model or model_for("feedback_generator")
    pv = prompt or fg.PROMPT_VERSION
    chosen = sample(build_items())[:limit] if limit else sample(build_items())
    by_id = {i["input"].answer_id: i["input"] for i in chosen}

    def one(item: dict, method: str) -> dict:
        inp = item["input"]
        out = fg.template(inp) if method == "template" else fg.run(inp, model=model, prompt_version=pv)
        return {**out.model_dump(), "system": method, "true_type": item["true_type"], "injected": item["injected"],
                "tutor_why": inp.why, "parsed_error_type": inp.parsed_error_type,
                "judge": judge(inp, out.headline, out.feedback)}

    jobs = [(i, m) for m in ("template", "llm") for i in chosen]
    with ThreadPoolExecutor(max_workers=workers) as pool:
        rows = list(pool.map(lambda j: one(*j), jobs))
    systems = {m: summarize([r for r in rows if r["system"] == m]) for m in ("template", "llm")}
    result = {
        "component": "feedback_generator", "split": split, "items": "simulated:s1_dev_v3 + parser "
        + latest_parser_result().name, "n_items": len(chosen), "per_verdict": dict(Counter(i["input"].verdict
                                                                                       for i in chosen)),
        "model": model, "prompt_version": pv, "template_version": fg.TEMPLATE_VERSION,
        "judge": {"model": model_for("feedback_judge"), "prompt": rows[0]["judge"].get("judge_prompt"),
                  "calibrated": False, "cost_usd": round(sum(r["judge"].get("judge_cost_usd", 0) for r in rows), 4)},
        "systems": systems,
        "targets": {"verdict_consistency": "100%", "faithfulness": ">= 0.90", "helpful": "above template"},
        "human_sample": write_human_sample(rows, by_id),
        "predictions": rows,
    }
    result["path"] = str(save_result("feedback_generator", split, f"{pv.split('/')[1]}_{model}_n{len(chosen)}",
                                     result))
    return result
