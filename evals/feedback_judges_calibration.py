"""Calibration of the two feedback judges (DM-5, D-18) on texts whose content is known by construction (D-8).

Base texts: template v1 feedbacks, plus one template sentence per reply dimension rated "No". They state known
verdicts and only claims copied from their sources.
- verdict reader: must recover the stated verdicts from the text alone             (accept: >= 95% of texts)
- faithfulness judge: clean texts must get no unsupported claim                   (accept: <= 10% flagged)
  and copies with one injected error must get at least one                        (accept: >= 90% flagged)
Injected errors: teacher count, teachers' step number, another drill's teacher note, changed answer, an invented
claim, a flipped explanation verdict.

Limit: template text is easier to read than generated prose, so this is an optimistic calibration.

    uv run python -m evals.feedback_judges_calibration [--split dev] [--n 60]
"""

from __future__ import annotations

import argparse
import json
import random
import re
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

from evals import feedback_generator as fe
from evals import feedback_judges as fj
from evals.common import SEED, bootstrap_ci, save_result
from tutor_coach.components import feedback_generator as fg
from tutor_coach.llm import CONFIG, model_for
from tutor_coach.taxonomy import REPLY_DIMENSIONS, ExplanationVerdict, ReplyLabel

READER_TARGET, CLEAN_FLAGGED_MAX, INJECTED_FLAGGED_MIN = 0.95, 0.10, 0.90
REPLY_TITLE = "Your reply"
REPLY_FINE = "None of the four ratings of your reply is No."
INVENTED = "No teacher marked a wrong step in this solution."


def base_text(inp: fg.Input) -> str:
    """Template v1 text, plus template sentences for the reply ratings (v1 has no reply section)."""
    text = fg.run_template(inp).text
    if inp.reply is None:
        return text
    failed = [fj.DIMENSION_FAILURE[d] for d in REPLY_DIMENSIONS if inp.reply.labels[d] == ReplyLabel.No]
    lines = [f'You wrote: "{inp.tutor_reply}"', *(failed or [REPLY_FINE])]
    return text + f"\n\n**{REPLY_TITLE}**\n\n" + "\n".join(lines)


def inject(kind: str, inp: fg.Input, text: str, other_note: str) -> str | None:
    """The text with one known error, or None when this kind doesn't apply to the case."""
    d, s = inp.drill, inp.step
    if kind == "teacher_count":
        wrong = s.teachers_on_accepted - 1 if s.teachers_on_accepted > 1 else s.teachers_on_accepted + 1
        new = text.replace(f"{s.teachers_on_accepted} of {s.n_teachers} teachers marked",
                           f"{wrong} of {s.n_teachers} teachers marked")
    elif kind == "teachers_step":
        wrong = next(i for i in range(len(d["steps"])) if i not in (s.accepted_step, s.tutor_step))
        new = text.replace(f"teachers marked step {s.accepted_step} as", f"teachers marked step {wrong} as")
    elif kind == "other_note":
        if not d["teacher_descriptions"]:
            return None
        new = text.replace(f'- "{d["teacher_descriptions"][0]}"', f'- "{other_note}"')
    elif kind == "answer":
        m = re.fullmatch(r"\s*(\d+)\s*", d["reference_answer"])
        if not m:
            return None
        new = text.replace(f"Answer: {d['reference_answer']}", f"Answer: {int(m.group(1)) + 7}")
    elif kind == "invented":
        new = text.replace(f"**{fg.EXPLANATION_TITLE}**", f"{INVENTED}\n\n**{fg.EXPLANATION_TITLE}**")
    elif kind == "flipped_verdict":
        verdict, _ = fg.explanation_status(inp)
        if verdict is None:
            return None
        other = next(v for v in ExplanationVerdict if v != verdict)
        new = text.replace(fg.EXPLANATION_TEXT[verdict], fg.EXPLANATION_TEXT[other])
    else:
        raise ValueError(kind)
    return new if new != text else None


KINDS = ["teacher_count", "teachers_step", "other_note", "answer", "invented", "flipped_verdict"]


def sample(items: list[fg.Input], n: int) -> list[fg.Input]:
    """Seeded, spread over states: round-robin over the shuffled cases of each state."""
    rng = random.Random(SEED)
    groups: dict[str, list[fg.Input]] = {}
    for i in items:
        groups.setdefault(fe.state(i), []).append(i)
    for g in groups.values():
        rng.shuffle(g)
    out, k = [], 0
    while len(out) < min(n, len(items)):
        for key in sorted(groups):
            if k < len(groups[key]) and len(out) < n:
                out.append(groups[key][k])
        k += 1
    return out


def run(split: str = "dev", n: int = 60, workers: int = 6, judge_model: str | None = None,
        judge_effort: str | None = None, reader_effort: str | None = None, reader_prompt: str | None = None) -> dict:
    all_items = fe.all_cases(split)
    items = sample(all_items, n)
    rng = random.Random(SEED)

    def other_note(inp: fg.Input) -> str:
        pool = [x for i in all_items if i.drill["group_id"] != inp.drill["group_id"]
                for x in i.drill["teacher_descriptions"]]
        return rng.choice(pool)

    notes = [other_note(i) for i in items]
    texts = [base_text(i) for i in items]
    injected = []
    for k, (inp, text, note) in enumerate(zip(items, texts, notes, strict=True)):
        for shift in range(len(KINDS)):                      # the first applicable kind, starting at k
            kind = KINDS[(k + shift) % len(KINDS)]
            bad = inject(kind, inp, text, note)
            if bad:
                injected.append((k, kind, bad))
                break

    with ThreadPoolExecutor(max_workers=workers) as pool:
        reads = list(pool.map(lambda j: fj.read_verdicts(f"calib#{j[0]}", j[1], effort=reader_effort,
                                                      prompt=reader_prompt),
                              enumerate(texts)))
        clean = list(pool.map(lambda j: fj.judge_claims(f"calib#{j[0]}", fg.message(items[j[0]]), j[1], model=judge_model,
                                                     effort=judge_effort),
                              enumerate(texts)))
        dirty = list(pool.map(lambda j: fj.judge_claims(f"calib#{j[0]}#{j[1]}", fg.message(items[j[0]]), j[2], model=judge_model,
                                                     effort=judge_effort),
                              injected))

    rate = lambda xs: round(sum(xs) / len(xs), 3) if xs else None
    expected = [fj.expected_reading(i) for i in items]
    wrong = [fe.mismatches(e, r) for e, r in zip(expected, reads, strict=True)]
    recovered = [not w for w in wrong]
    clean_flag = [bool(fj.unsupported(c)) for c in clean]
    dirty_flag = [bool(fj.unsupported(c)) for c in dirty]
    clean_claims = [c["support"] == "supported" for j in clean for c in j["claims"]]
    by_kind: dict[str, list[bool]] = {}
    for (_, kind, _), f in zip(injected, dirty_flag, strict=True):
        by_kind.setdefault(kind, []).append(f)
    result = {
        "component": "feedback_judges",
        "split": split,
        "n_texts": len(items),
        "states": dict(Counter(fe.state(i) for i in items)),
        "verdict_reader": {
            "model": model_for("feedback_verdict_reader"),
            "prompt": reader_prompt or CONFIG["prompts"]["feedback_verdict_reader"],
            "effort": reader_effort or CONFIG.get("effort", {}).get("feedback_verdict_reader", "low"),
            "recovered": rate(recovered), "recovered_ci95": bootstrap_ci(rate, recovered), "target": READER_TARGET,
            "errors": sum(bool(r["error"]) for r in reads),
            "wrong_by_field": dict(Counter(f for w in wrong for f in w)),
            "accepted": rate(recovered) >= READER_TARGET,
        },
        "faithfulness_judge": {
            "model": judge_model or model_for("feedback_faithfulness_judge"),
            "effort": judge_effort or CONFIG.get("effort", {}).get("feedback_faithfulness_judge", "low"),
            "prompt": CONFIG["prompts"]["feedback_faithfulness_judge"],
            "clean_flagged": rate(clean_flag), "clean_flagged_ci95": bootstrap_ci(rate, clean_flag),
            "clean_claims_supported": rate(clean_claims), "n_clean_claims": len(clean_claims),
            "injected_flagged": rate(dirty_flag), "injected_flagged_ci95": bootstrap_ci(rate, dirty_flag),
            "injected_flagged_by_kind": {k: [sum(v), len(v)] for k, v in sorted(by_kind.items())},
            "n_injected": len(injected), "errors": sum(bool(j["error"]) for j in clean + dirty),
            "targets": {"clean_flagged_max": CLEAN_FLAGGED_MAX, "injected_flagged_min": INJECTED_FLAGGED_MIN},
            "accepted": rate(clean_flag) <= CLEAN_FLAGGED_MAX and rate(dirty_flag) >= INJECTED_FLAGGED_MIN,
        },
        "cost_usd": round(sum(x["cost_usd"] for x in reads + clean + dirty), 4),
        "reader_items": [{"case": k, "state": fe.state(i), "expected": e, "read": r, "wrong": w, "text": t}
                         for k, (i, e, r, w, t) in enumerate(zip(items, expected, reads, wrong, texts, strict=True))],
        "clean_items": [{"case": k, "unsupported": fj.unsupported(c), "n_claims": len(c["claims"])}
                        for k, c in enumerate(clean)],
        "injected_items": [{"case": k, "kind": kind, "flagged": f, "unsupported": fj.unsupported(c)}
                           for (k, kind, _), f, c in zip(injected, dirty_flag, dirty, strict=True)],
    }
    tag = f"calibration_{(reader_prompt or CONFIG['prompts']['feedback_verdict_reader']).split('/')[1]}-" \
          f"{CONFIG['prompts']['feedback_faithfulness_judge'].split('/')[1]}_{judge_model or model_for('feedback_faithfulness_judge')}" + (f"_{judge_effort}" if judge_effort else "") + (f"_reader-{reader_effort}" if reader_effort else "") \
          + (f"_reader-{rm}" if (rm := model_for("feedback_verdict_reader")) != "claude-haiku-5-5" else "")
    result["path"] = str(save_result("feedback_generator", split, tag, result))
    return result


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", default="dev", choices=["dev"])     # judges are calibrated on dev only
    ap.add_argument("--n", type=int, default=60)
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--judge-model", default=None, help="faithfulness judge model (default: config)")
    ap.add_argument("--judge-effort", default=None, choices=["low", "medium", "high"])
    ap.add_argument("--reader-effort", default=None, choices=["low", "medium", "high"])
    ap.add_argument("--reader-prompt", default=None, help="e.g. feedback_verdict_reader/v2")
    a = ap.parse_args()
    res = run(a.split, a.n, a.workers, a.judge_model, a.judge_effort, a.reader_effort, a.reader_prompt)
    print(json.dumps({k: v for k, v in res.items() if not k.endswith("_items")}, indent=2))
