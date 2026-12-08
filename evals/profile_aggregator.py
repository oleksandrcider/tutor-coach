"""Eval for profile_aggregator (DM-6): does the profile built from the system's grades name the same top weakness
as the profile built from human labels?

Protocol (docs/01_business_understanding/03_data_mining_goals.md, "Profile check (DM-6)"): MRBench's 8 repliers act
as tutors in disjoint 20-reply assessments (data/processed/profile_assessments_<split>.jsonl; dev 40, test 32).
Per assessment the aggregator runs twice with the same rule (config `profile`: needs_work from a 40% rate in at least 3 replies, D-23;
fine when the 95% interval is below the 40% bar, D-21 and D-24):
- gold: MRBench's human label per reply and dimension (all labels; the D-17 clean set is for the scorer's per-label
  metric, the profile protocol uses the human labels as they are);
- predicted: the reply scorer's labels (config model and prompt), the dialogue as context, as the annotators saw it.
A reply shows a reply weakness when its dimension is rated "No" (D-11). A reply the scorer failed on is dropped
from both profiles of that assessment.

Clean gold (D-17, user decision 2026-12-06): when `data/processed/reply_label_review_<split>_assess.jsonl` exists
(blind Opus review, `scripts/review_reply_labels.py --subset assess`), or else the full-split review (test), a dimension whose human label was judged
debatable is dropped for that reply from both profiles (not applicable), and the clean result is the headline;
the raw-label result is kept under "raw".

Metrics (D-21):
- flag agreement: share of (assessment, weakness) cells where both profiles give the same flag (needs_work / fine /
  not_enough_evidence) (target >= 80%), 95% bootstrap CI over assessments; plus the count of opposite flags
  (needs_work in one profile, fine in the other);
- false-weakness rate: needs_work flags in the predicted profile that the gold profile doesn't flag needs_work, over
  all predicted needs_work flags (target <= 20%), CI over assessments;
- top-1 agreement: same top weakness, "none" included (reported; the D-20 target, replaced by flag agreement);
- agreement vs number of replies: the same on the first 5, 10, 15 and 20 replies of each assessment;
- baselines: every assessment gets the most common gold top weakness (top-1), and every cell the most common
  gold flag (flag agreement);
- ceiling: how often a tutor's gold profile matches itself across two different assessments of the same tutor
  (all pairs), for top-1 and for flags. With 20 replies per assessment even perfect labels can't do much better.
Nothing is tuned here: the bar and the needs-work rate were chosen by the user (D-21, D-23, D-24) and apply to both profiles.

    uv run python -m evals.run profile_aggregator --limit 1     # pilot: first assessment only
    uv run python -m evals.run profile_aggregator               # dev: all 40 assessments
"""

from __future__ import annotations

from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from itertools import combinations

from evals.common import PROCESSED, bootstrap_ci, read_jsonl, save_result
from evals.reply_scorer import load_review, replies
from tutor_coach.components import profile_aggregator as pa
from tutor_coach.components import reply_scorer as rs
from tutor_coach.llm import CONFIG, model_for
from tutor_coach.taxonomy import REPLY_DIMENSIONS, REPLY_WEAKNESSES, LabelReview, ProfileFlag

LENGTHS = [5, 10, 15, 20]
CLEAR = LabelReview("clear")
OPPOSITE = {ProfileFlag.needs_work.value, ProfileFlag.fine.value}


def assessment_reply_ids(split: str) -> set[str]:
    """Reply item ids (dialogue#tutor) used by the split's DM-6 assessments."""
    return {f"{d}#{a['tutor']}" for a in read_jsonl(PROCESSED / f"profile_assessments_{split}.jsonl")
            for d in a["item_ids"]}


def profile(tutor_id: str, rows: list[tuple[str, dict]]) -> pa.Output:
    """rows: (reply item id, dimension -> label) in assessment order."""
    drills = [pa.DrillEvidence(drill_id=i, shown=pa.reply_shown(labels)) for i, labels in rows]
    return pa.run(pa.Input(tutor_id=tutor_id, drills=drills))


def reported(p: pa.Output) -> set[str]:
    return {s.weakness for s in p.weaknesses if s.reported}


def flags(p: pa.Output) -> list[str | None]:
    """Flag per reply weakness, in taxonomy order (None when no reply could show it)."""
    by = {s.weakness: s.flag for s in p.weaknesses}
    return [by[w].value if by[w] else None for w in REPLY_WEAKNESSES]


def compare(pairs: list[tuple[pa.Output, pa.Output]]) -> dict:
    """pairs: (gold profile, predicted profile) per assessment."""
    def top1(ps):
        return sum(g.top_weakness == q.top_weakness for g, q in ps) / len(ps) if ps else 0.0

    def false_weakness(ps):
        flagged = sum(len(reported(q)) for _, q in ps)
        return sum(len(reported(q) - reported(g)) for g, q in ps) / flagged if flagged else 0.0

    def agreement(ps):
        cells = [(f, h) for g, q in ps for f, h in zip(flags(g), flags(q), strict=True) if f and h]
        return sum(f == h for f, h in cells) / len(cells) if cells else 0.0

    opposite = sum({f, h} == OPPOSITE for g, q in pairs for f, h in zip(flags(g), flags(q), strict=True))
    flagged = sum(len(reported(q)) for _, q in pairs)
    return {"n": len(pairs), "flag_agreement": round(agreement(pairs), 3),
            "flag_agreement_ci95": bootstrap_ci(agreement, pairs), "opposite_flags": opposite,
            "top1": round(top1(pairs), 3), "top1_ci95": bootstrap_ci(top1, pairs),
            "false_weakness": round(false_weakness(pairs), 3), "false_weakness_ci95": bootstrap_ci(false_weakness, pairs),
            "predicted_weaknesses": flagged, "false_weaknesses": sum(len(reported(q) - reported(g)) for g, q in pairs)}


def baseline(gold: list[pa.Output]) -> dict:
    """Every assessment gets the most common gold top weakness, reported alone."""
    major = Counter(g.top_weakness for g in gold).most_common(1)[0][0]
    flagged = {major} - {pa.NO_WEAKNESS}
    false = sum(len(flagged - reported(g)) for g in gold)
    cells = [f for g in gold for f in flags(g) if f]
    major_flag = Counter(cells).most_common(1)[0][0] if cells else None
    return {"top_weakness": major, "top1": round(sum(g.top_weakness == major for g in gold) / len(gold), 3),
            "false_weakness": round(false / (len(flagged) * len(gold)), 3) if flagged else 0.0,
            "flag": major_flag, "flag_agreement": round(sum(f == major_flag for f in cells) / len(cells), 3)
            if cells else None}


def ceiling(tutors: list[str], gold: list[pa.Output]) -> dict:
    """Top-1 agreement of each tutor's gold profile with itself across two different assessments (all pairs)."""
    by: dict[str, list[pa.Output]] = {}
    for t, g in zip(tutors, gold, strict=True):
        by.setdefault(t, []).append(g)
    pairs = [(x, y) for ps in by.values() for x, y in combinations(ps, 2)]
    cells = [(f, h) for x, y in pairs for f, h in zip(flags(x), flags(y), strict=True) if f and h]
    false = sum(len(reported(y) - reported(x)) + len(reported(x) - reported(y)) for x, y in pairs)
    flagged = sum(len(reported(x)) + len(reported(y)) for x, y in pairs)
    return {"top1": round(sum(x.top_weakness == y.top_weakness for x, y in pairs) / len(pairs), 3) if pairs else None,
            "flag_agreement": round(sum(f == h for f, h in cells) / len(cells), 3) if cells else None,
            "false_weakness": round(false / flagged, 3) if flagged else None, "pairs": len(pairs),
            "gold_top_by_tutor": {t: dict(Counter(g.top_weakness for g in v)) for t, v in by.items()}}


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

    # the assessment replies are a subset of the split, so the full-split review (test) serves when no subset file exists
    review = (load_review(split, "assess") or load_review(split, None)) if not limit else None

    def clear(item_id: str, labels: dict) -> dict:
        """Drop the dimensions whose human label the blind review judged debatable (D-17); all kept if no review."""
        if review is None:
            return labels
        verdicts = review.get(item_id)
        return {d: v for d, v in labels.items() if verdicts and verdicts[d] == CLEAR}

    def evaluate(clean: bool) -> dict:
        def pairs_at(n: int) -> list[tuple[pa.Output, pa.Output]]:
            out = []
            for a, ids in zip(assessments, order, strict=True):
                kept = [i for i in ids[:n] if i in pred_labels]
                g = [(i, clear(i, by_id[i]["gold"]) if clean else by_id[i]["gold"]) for i in kept]
                q = [(i, clear(i, pred_labels[i]) if clean else pred_labels[i]) for i in kept]
                out.append((profile(a["assessment_id"], g), profile(a["assessment_id"], q)))
            return out

        by_length = {n: compare(pairs_at(n)) for n in LENGTHS}
        final = pairs_at(20)
        gold = [g for g, _ in final]
        by_tutor: dict[str, list[bool]] = {}
        for a, (g, q) in zip(assessments, final, strict=True):
            by_tutor.setdefault(a["tutor"], []).append(g.top_weakness == q.top_weakness)
        mismatch = Counter("agree" if g.top_weakness == q.top_weakness else "invented"
                           if g.top_weakness == pa.NO_WEAKNESS else "missed" if q.top_weakness == pa.NO_WEAKNESS
                           else "different weakness" for g, q in final)
        return {
            "summary": by_length[20], "by_length": by_length,
            "baseline_majority": baseline(gold),
            "ceiling_same_tutor": ceiling([a["tutor"] for a in assessments], gold),
            "mismatches": dict(mismatch),
            "gold_top": dict(Counter(g.top_weakness for g in gold)),
            "predicted_top": dict(Counter(q.top_weakness for _, q in final)),
            "top1_by_tutor": {t: round(sum(v) / len(v), 3) for t, v in by_tutor.items()},
            "assessments": [{"assessment_id": a["assessment_id"], "tutor": a["tutor"],
                             "gold_top": g.top_weakness, "predicted_top": q.top_weakness,
                             "gold_reported": sorted(reported(g)), "predicted_reported": sorted(reported(q)),
                             "gold_flags": flags(g), "predicted_flags": flags(q),
                             "gold_rates": {s.weakness: s.rate for s in g.weaknesses},
                             "predicted_rates": {s.weakness: s.rate for s in q.weaknesses}}
                            for a, (g, q) in zip(assessments, final, strict=True)],
        }

    raw = evaluate(clean=False)
    clean = evaluate(clean=True) if review is not None else None
    main = clean or raw
    result = {
        "component": "profile_aggregator", "split": split, "reply_scorer_model": model,
        "reply_scorer_prompt": prompt, "reply_scorer_effort": effort,
        "n_assessments": len(assessments), "n_replies": len(needed), "scorer_errors": len(needed) - len(pred_labels),
        "bar": CONFIG["profile"]["bar"], "needs_work_rate": CONFIG["profile"]["needs_work_rate"],
        "min_occurrences": CONFIG["profile"]["min_occurrences"],
        "rule": "needs_work: rate >= needs_work_rate and occurrences >= min_occurrences (D-23); fine: 95% Wilson interval below bar (D-21, bar from D-24)",
        "gold": "clean (debatable labels dropped from both profiles)" if clean else "raw human labels",
        "labels_set_aside": ({d: sum(1 for i in needed if review.get(i) and review[i][d] != CLEAR)
                              for d in REPLY_DIMENSIONS} if review is not None else None),
        "target": "flag agreement >= 0.80, false-weakness (false needs_work) <= 0.20 at 20 replies (DM-6, D-21, D-23)",
        **{k: v for k, v in main.items()},
        "raw": {k: v for k, v in raw.items() if k != "assessments"} if clean else None,
        "cost_usd": round(sum(o.cost_usd for o in outs.values()), 4),
    }
    tag = f"{prompt.split('/')[1]}_{model}" + (f"_pilot{limit}" if limit else "")
    result["path"] = str(save_result("profile_aggregator", split, tag, result))
    return result
