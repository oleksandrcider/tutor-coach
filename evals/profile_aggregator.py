"""Eval: error grader + profile aggregator end to end on simulated tutors (DM-3 diagnosis part, DM-6).

Pipeline per persona: reasoning_parser (real LLM output, from a saved parser result) -> error_grader ->
profile_aggregator. Also runs the same aggregation on gold beliefs ("perfect parser") to separate parser error
from the ceiling set by the 20-drill design.

Metrics (why):
- top-1 accuracy vs planned weakness (business view: does the assessment reveal the tendency?) and vs realized
  weakness (system view: given the answers, did the system get it right?) — success criterion: >= 80%.
- top-3 hit rate: the expert sees a ranked list, so a correct weakness in 2nd/3rd place still helps.
- false-weakness rate on competent personas: the system must not invent a weakness (target <= 20%).
- grader: false-penalty rate (clean answer graded wrong) and miss rate (injected answer graded correct).
"""

from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path

import yaml

from evals.common import RESULTS, ROOT, bootstrap_ci, save_result
from tutor_coach.components import error_grader, profile_aggregator, reasoning_parser
from tutor_coach.llm import model_for
from tutor_coach.taxonomy import NO_WEAKNESS

PERSONAS = yaml.safe_load((ROOT / "data" / "simulated" / "personas.yaml").read_text(encoding="utf-8"))["personas"]


def latest_parser_result() -> Path:
    """Latest full-dev parser result for the configured prompt version and model."""
    version = reasoning_parser.PROMPT_VERSION.split("/")[1]
    files = sorted((RESULTS / "reasoning_parser").glob(f"*_dev_{version}_{model_for('reasoning_parser')}_all.json"))
    if not files:
        raise SystemExit(f"run the reasoning_parser eval ({version}) on all dev answers first")
    return files[-1]


def profiles(rows: list[dict], label_key: str) -> dict[str, profile_aggregator.Output]:
    by_p = defaultdict(list)
    for r in rows:
        by_p[r["answer_id"].split(":")[0]].append(r)
    out = {}
    for pid, rs in by_p.items():
        graded = []
        for r in rs:
            v = error_grader.run(error_grader.Input(conv_id=r["conv_id"], parsed_error_type=r[label_key],
                                                    acceptable_error_types=r["acceptable"]))
            graded.append(profile_aggregator.GradedDrill(conv_id=r["conv_id"], true_error_type=r["true_type"],
                                                         verdict=v.verdict, tutor_why=r["why"]))
            r[f"verdict_{label_key}"] = v.verdict
        out[pid] = profile_aggregator.run(profile_aggregator.Input(tutor_id=pid, drills=graded))
    return out


def score(prof: dict, truth: dict[str, str]) -> dict:
    pids = sorted(truth)
    hits = [prof[p].top_weakness == truth[p] for p in pids]
    weak = [p for p in pids if truth[p] != NO_WEAKNESS]
    competent = [p for p in pids if truth[p] == NO_WEAKNESS]
    top3 = [truth[p] in [w.weakness for w in prof[p].ranked[:3]] for p in weak]
    return {
        "top1_accuracy": round(sum(hits) / len(hits), 3), "top1_ci95": bootstrap_ci(lambda s: sum(s) / len(s), hits),
        "top3_hit_rate_weak_personas": round(sum(top3) / len(top3), 3) if top3 else None,
        "false_weakness_rate_competent": round(sum(prof[p].top_weakness != NO_WEAKNESS for p in competent)
                                               / len(competent), 3) if competent else None,
        "n_personas": len(pids),
    }


def run(split: str = "dev", **_) -> dict:
    path = latest_parser_result()
    parser = json.loads(path.read_text(encoding="utf-8"))
    sim = {f"{r['persona_id']}:{r['conv_id']}": r for r in
           map(json.loads, (ROOT / "data" / "simulated" / "answers" / "s1_dev_v3.jsonl").read_text().splitlines())}
    rows = []
    for p in parser["predictions"]:
        s = sim[p["answer_id"]]
        rows.append({"answer_id": p["answer_id"], "conv_id": s["conv_id"], "true_type": s["true_type"],
                     "acceptable": s["acceptable_error_types"], "why": p["why"], "injected": s["injected"],
                     "parsed": None if p["pred"] == "error" else p["pred"], "believed": s["believed_type"]})

    system = profiles(rows, "parsed")
    perfect = profiles(rows, "believed")
    planned = {p["persona_id"]: p["gold_top_weakness"] for p in PERSONAS}
    realized = {pid: prof.top_weakness for pid, prof in perfect.items()}   # what the answers actually show

    clean = [r for r in rows if not r["injected"]]
    inj = [r for r in rows if r["injected"]]
    result = {
        "component": "profile_aggregator+error_grader", "split": split, "parser_result": path.name,
        "parser_model": parser["model"], "parser_prompt": parser["prompt_version"],
        "grader": {
            "false_penalty_rate": round(sum(r["verdict_parsed"] == "wrong" for r in clean) / len(clean), 3),
            "miss_rate": round(sum(r["verdict_parsed"] == "correct" for r in inj) / len(inj), 3),
            "unclear_rate": round(sum(r["verdict_parsed"] == "unclear" for r in rows) / len(rows), 3),
            "n_clean": len(clean), "n_injected": len(inj),
        },
        "system_vs_planned": score(system, planned),
        "system_vs_realized": score(system, realized),
        "perfect_parser_vs_planned": score(perfect, planned),
        "targets": {"top1": ">= 0.80", "false_weakness_competent": "<= 0.20", "false_penalty": "<= 0.10"},
        "per_persona": {pid: {"planned": planned[pid], "realized": realized[pid], "system": system[pid].top_weakness,
                              "system_ranked": [(w.weakness, w.wrong, w.drills) for w in system[pid].ranked],
                              "unclear": system[pid].unclear} for pid in sorted(planned)},
    }
    result["path"] = str(save_result("profile_aggregator", split, f"{parser['prompt_version'].replace('/', '-')}"
                                                                  f"_{parser['model']}", result))
    return result
