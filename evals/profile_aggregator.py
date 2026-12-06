"""Eval for profile_aggregator (DM-6): does the profile built from the system's grades name the same top weakness
as the profile built from human labels?

Protocol (docs/01_business_understanding/03_data_mining_goals.md, "Profile check (DM-6)"): MRBench's 8 repliers act
as tutors in disjoint 20-reply assessments (data/processed/profile_assessments_<split>.jsonl; dev 40, test 32).
Per assessment the aggregator runs twice with the same rule and margin:
- gold: MRBench's human label per reply and dimension (all labels; the D-17 clean set is for the scorer's per-label
  metric, the profile protocol uses the human labels as they are);
- predicted: the reply scorer's labels (config model and prompt), the dialogue as context, as the annotators saw it.
A reply shows a reply weakness when its dimension is rated "No" (D-11). A reply the scorer failed on is dropped
from both profiles of that assessment.

Metrics:
- top-1 agreement: same top weakness, "none" included (target >= 80%), 95% bootstrap CI over assessments;
- false-weakness rate: weaknesses the predicted profile reports that the gold profile doesn't, over all weaknesses
  the predicted profile reports (target <= 20%), CI over assessments;
- agreement vs number of replies: the same on the first 5, 10, 15 and 20 replies of each assessment;
- baseline: every assessment gets the most common gold top weakness.
`margin` is chosen on dev only, by top-1 agreement at 20 replies (ties: lower false-weakness rate, then the smaller
margin), from MARGINS; test uses config `profile.margin`.

    uv run python -m evals.run profile_aggregator --limit 1     # pilot: first assessment only
    uv run python -m evals.run profile_aggregator               # dev: all 40 assessments, margin sweep
"""

from __future__ import annotations

from collections import Counter
from concurrent.futures import ThreadPoolExecutor

from evals.common import PROCESSED, bootstrap_ci, read_jsonl, save_result
from evals.reply_scorer import replies
from tutor_coach.components import profile_aggregator as pa
from tutor_coach.components import reply_scorer as rs
from tutor_coach.llm import CONFIG, model_for

MARGINS = [0.0, 0.05, 0.10, 0.15, 0.20]
LENGTHS = [5, 10, 15, 20]


def profile(tutor_id: str, rows: list[tuple[str, dict]], margin: float) -> pa.Output:
    """rows: (reply item id, dimension -> label) in assessment order."""
    drills = [pa.DrillEvidence(drill_id=i, shown=pa.reply_shown(labels)) for i, labels in rows]
    return pa.run(pa.Input(tutor_id=tutor_id, drills=drills, margin=margin))


def reported(p: pa.Output) -> set[str]:
    return {s.weakness for s in p.weaknesses if s.reported}


def compare(pairs: list[tuple[pa.Output, pa.Output]]) -> dict:
    """pairs: (gold profile, predicted profile) per assessment."""
    def top1(ps):
        return sum(g.top_weakness == q.top_weakness for g, q in ps) / len(ps) if ps else 0.0

    def false_weakness(ps):
        flagged = sum(len(reported(q)) for _, q in ps)
        return sum(len(reported(q) - reported(g)) for g, q in ps) / flagged if flagged else 0.0

    flagged = sum(len(reported(q)) for _, q in pairs)
    return {"n": len(pairs), "top1": round(top1(pairs), 3), "top1_ci95": bootstrap_ci(top1, pairs),
            "false_weakness": round(false_weakness(pairs), 3), "false_weakness_ci95": bootstrap_ci(false_weakness, pairs),
            "predicted_weaknesses": flagged, "false_weaknesses": sum(len(reported(q) - reported(g)) for g, q in pairs)}


def run(split: str = "dev", model: str | None = None, limit: int | None = None, workers: int = 8,
        prompt: str | None = None, effort: str | None = None, **_) -> dict:
    model = model or model_for("reply_scorer")
    prompt = prompt or CONFIG["prompts"]["reply_scorer"]
    effort = effort or CONFIG.get("effort", {}).get("reply_scorer", "low")
    assessments = read_jsonl(PROCESSED / f"profile_assessments_{split}.jsonl")[:limit]
    by_id = {r["item_id"]: r for r in replies(split)}
    order = [[f"{d}#{a['tutor']}" for d in a["item_ids"]] for a in assessments]
    needed = sorted({i for ids in order for i in ids})

    def score(item_id: str) -> rs.Output:
        r = by_id[item_id]
        return rs.run(rs.Input(item_id=item_id, dialogue=r["dialogue"], reply=r["reply"],
                               reference_solution=r["reference_solution"]),
                      model=model, prompt_version=prompt, effort=effort)

    with ThreadPoolExecutor(max_workers=workers) as pool:
        outs = dict(zip(needed, pool.map(score, needed), strict=True))
    pred_labels = {i: {d: v.value for d, v in o.labels.items()} for i, o in outs.items() if o.labels}

    def pairs_at(margin: float, n: int) -> list[tuple[pa.Output, pa.Output]]:
        out = []
        for a, ids in zip(assessments, order, strict=True):
            kept = [i for i in ids[:n] if i in pred_labels]
            out.append((profile(a["assessment_id"], [(i, by_id[i]["gold"]) for i in kept], margin),
                        profile(a["assessment_id"], [(i, pred_labels[i]) for i in kept], margin)))
        return out

    sweep = {m: {n: compare(pairs_at(m, n)) for n in LENGTHS} for m in MARGINS}
    if split == "dev":
        chosen = max(MARGINS, key=lambda m: (sweep[m][20]["top1"], -sweep[m][20]["false_weakness"], -m))
    else:
        chosen = CONFIG["profile"]["margin"]
        sweep.setdefault(chosen, {n: compare(pairs_at(chosen, n)) for n in LENGTHS})
    final = pairs_at(chosen, 20)
    gold_tops = Counter(g.top_weakness for g, _ in final)
    major = gold_tops.most_common(1)[0][0]
    by_tutor: dict[str, list[bool]] = {}
    for a, (g, q) in zip(assessments, final, strict=True):
        by_tutor.setdefault(a["tutor"], []).append(g.top_weakness == q.top_weakness)

    result = {
        "component": "profile_aggregator", "split": split, "reply_scorer_model": model,
        "reply_scorer_prompt": prompt, "reply_scorer_effort": effort,
        "n_assessments": len(assessments), "n_replies": len(needed), "scorer_errors": len(needed) - len(pred_labels),
        "min_occurrences": CONFIG["profile"]["min_occurrences"],
        "margin": chosen, "margin_chosen_on": "dev" if split == "dev" else "config (chosen on dev)",
        "target": "top-1 >= 0.80, false-weakness <= 0.20 at 20 replies (DM-6)",
        "summary": sweep[chosen][20],
        "by_length": {n: sweep[chosen][n] for n in LENGTHS},
        "margin_sweep": {m: {n: {k: sweep[m][n][k] for k in ("top1", "false_weakness")} for n in LENGTHS}
                         for m in sweep},
        "baseline_majority": {"top_weakness": major, "top1": round(gold_tops[major] / len(final), 3)},
        "gold_top": dict(gold_tops), "predicted_top": dict(Counter(q.top_weakness for _, q in final)),
        "top1_by_tutor": {t: round(sum(v) / len(v), 3) for t, v in by_tutor.items()},
        "cost_usd": round(sum(o.cost_usd for o in outs.values()), 4),
        "assessments": [{"assessment_id": a["assessment_id"], "tutor": a["tutor"],
                         "gold_top": g.top_weakness, "predicted_top": q.top_weakness,
                         "gold_reported": sorted(reported(g)), "predicted_reported": sorted(reported(q)),
                         "gold_rates": {s.weakness: s.rate for s in g.weaknesses},
                         "predicted_rates": {s.weakness: s.rate for s in q.weaknesses}}
                        for a, (g, q) in zip(assessments, final, strict=True)],
    }
    tag = f"{prompt.split('/')[1]}_{model}" + (f"_pilot{limit}" if limit else "")
    result["path"] = str(save_result("profile_aggregator", split, tag, result))
    return result
