"""Data for the Presentation page (/presentation): the project on one page, for the course demo.

Everything that can go stale is read from the repo's own files on each request, never typed into the template:
components from registry.yaml, model / prompt / effort from config.yaml, the evaluation table from
docs/05_evaluation/01_eval_summary.md, the agent rules and skills from AGENTS.md, the phase moves from
docs/crisp-dm-log.md. The traced drill is one real run stored in walkthrough.json. No LLM calls.
"""

from __future__ import annotations

import contextlib
import json
import re
from pathlib import Path

import yaml
from markupsafe import Markup, escape

HERE = Path(__file__).parent
ROOT = HERE.parents[2]
EVAL_SUMMARY = ROOT / "docs" / "05_evaluation" / "01_eval_summary.md"
LOG = ROOT / "docs" / "crisp-dm-log.md"
AGENTS = ROOT / "AGENTS.md"

# Plain-verb names for the page (the registry keeps the code names).
VERBS = {"drill_selector": "Pick the drills", "step_grader": "Grade the step",
         "explanation_grader": "Grade the explanation", "reply_scorer": "Rate the reply",
         "feedback_generator": "Write the feedback", "profile_aggregator": "Build the profile"}

# Why each metric was chosen (decisions D-6, D-11, D-12, D-16–D-18, D-21 in 03_data_mining_goals.md).
WHY_METRIC = {
    "drill_selector": "Coverage, because a weakness can only show up if its kind of drill is in the assessment often enough.",
    "step_grader": "The grader is an exact match, so the open question is the key itself: how often a real teacher's step would be marked wrong by the majority rule.",
    "explanation_grader": "Two error rates instead of one accuracy: penalising a correct explanation costs a good tutor a false weakness, missing a wrong one hides a real one.",
    "reply_scorer": "Precision, recall and F1 of “No”: it is the only label that becomes a weakness, and most replies are “Yes”, so overall agreement would hide the errors that matter.",
    "feedback_generator": "Does the text say what the graders decided (verdict consistency), and is every claim in it backed by its sources (faithfulness, claim by claim).",
    "profile_aggregator": "Per weakness, does the profile from the system's grades give the same flag (needs work / fine / not enough evidence) as the one from human labels, next to a trivial baseline and a same-tutor ceiling, plus how many “needs work” flags are false.",
}

# The one result per component that the scoreboard leads with: (text that identifies the row in the eval summary,
# the plain-words name shown for it). If no row matches, the first row with a target is used.
HEADLINE = {
    "drill_selector": ("Coverage", "Every assessment covers each kind of drill"),
    "step_grader": ("teachers' steps marked correct", "Real teachers' steps the grader marks correct"),
    "explanation_grader": ("False penalty, **test**, reviewed", "Correct explanations wrongly penalised"),
    "reply_scorer": ("F1 of", "Catching a bad reply: F1 of “No” per dimension"),
    "feedback_generator": ("Verdict consistency", "Feedback says what the graders decided"),
    "profile_aggregator": ("Flag agreement", "Profile flags agree with the human-label profile"),
}
# The MRBench dialogue shown on the data slide, and which of its eight repliers (one expert, two models).
MRBENCH_EXAMPLE = ("m_3660-a26cf722-9f4c-4e4d-b38b-bbb00c5172e2", ("Expert", "Gemini", "Sonnet"))
# The four reply dimensions in plain words, in the taxonomy's order: what the rater asks, and what a "No" looks like.
DIMENSION_MEANINGS = (
    ("Did the tutor notice that there is a mistake?", "Praises a wrong answer, or moves on."),
    ("Did the tutor point to where the mistake is?", "Says something is off, but not where."),
    ("Did the tutor give correct, useful help?", "No help at all, or a wrong hint."),
    ("Does the student know what to do next?", "Leaves the student with no next step."),
)
# Human labels the review judged debatable, shown on the reply-metrics slide: (dialogue, replier), the dimension
# index in the taxonomy's order, and the review's reason in one line. Picked to read without the dialogue.
DEBATABLE_EXAMPLES = (
    (("m_5860-7de903b2-d8bc-4a5f-bffd-f70249ce2be8", "Expert"), 1, "It names the step to recheck, so “No” is hard to defend."),
    (("m_5421-75ca3c9e-3dfb-46f7-affe-9dc6e576a658", "Phi3"), 2, "The problem is about a buy-one-get-one price. An irrelevant hint counts as “No”."),
    (("m_5531-8ca74539-d47a-4178-ab6a-f5ba5e76a49f", "Expert"), 3, "It hands over the answer and asks nothing of the student."),
)
_FILE = re.compile(r",?\s*`[^`]+\.(?:jsonl|json|sha256|md|py)`")

_BOLD, _EM, _CODE = re.compile(r"\*\*(.+?)\*\*"), re.compile(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])"), re.compile(r"`(.+?)`")


def inline(text: str) -> Markup:
    """The little markdown the docs use inside table cells and list items: bold, italics, code."""
    s = str(escape(text))
    s = _CODE.sub(r"<code>\1</code>", s)
    s = _BOLD.sub(r"<b>\1</b>", s)
    return Markup(_EM.sub(r"<em>\1</em>", s))


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8") if path.exists() else ""


def _table(text: str, header_starts: str) -> list[dict[str, str]]:
    """First markdown table whose header row starts with header_starts, as dicts keyed by header."""
    lines = text.splitlines()
    for i, line in enumerate(lines):
        if line.startswith(header_starts):
            head = [c.strip() for c in line.strip().strip("|").split("|")]
            rows = []
            for row in lines[i + 2:]:
                if not row.startswith("|"):
                    break
                cells = [c.strip() for c in row.strip().strip("|").split("|")]
                if len(cells) == len(head):
                    rows.append(dict(zip(head, cells, strict=True)))
            return rows
    return []


def _verdict(cell: str) -> dict:
    plain = cell.replace("**", "").strip()
    low = plain.lower()
    if low.startswith("not met"):
        kind, label, rest = "not", "Not met", plain[7:]
    elif low.startswith("met"):
        kind, label, rest = "met", "Met", plain[3:]
    elif "not met" in low:
        cut = low.index("not met") + 7
        kind, label, rest = "not", _first_upper(plain[:cut]), plain[cut:]
    elif plain in ("", "—", "-"):
        kind, label, rest = "none", "Reported", ""
    else:
        head, _, rest = re.split(r"([:;])", plain, maxsplit=1) if re.search(r"[:;]", plain) else (plain, "", "")
        kind, label = "note", head.strip().capitalize()
    detail = rest.lstrip(" :;,.").strip()
    short = re.split(r"(?<=[^\d])\.\s", detail, maxsplit=1)[0].rstrip(".")
    if len(short) > 80:   # one line in the table; the full sentence is in the complete list
        short = re.split(r":\s|,\s(?=but\b)|;\s(?![^(]*\))", short, maxsplit=1)[0]
    return {"kind": kind, "label": label, "detail": inline(detail), "short": inline(short)}


def _dimension_names() -> list[str]:
    """Short names of the reply dimensions, in taxonomy order (Mistake_Identification -> Identification)."""
    tax = yaml.safe_load(_read(ROOT / "data" / "taxonomy.yaml")) or {}
    dims = next((v["dimensions"] for v in tax.values() if isinstance(v, dict) and "dimensions" in v), [])
    return [d.replace("Mistake_", "").replace("Providing_", "").replace("_", " ") for d in dims]


def _score(cell: str, dims: list[str] | None = None) -> dict:
    """Lead figure(s) large, the rest small. 'a (ci) / b (ci); more' leads with 'a / b' and keeps the full text.
    Four slash-separated figures get the reply dimensions' names (parts); 'flag agreement 0.83' leads with the figure."""
    plain = cell.replace("**", "").strip()
    first = re.sub(r"\s*\([^)]*\)", "", plain.split(";", 1)[0])
    lead = first.split(", ", 1)[0].strip()
    named = re.fullmatch(r"([A-Za-z][A-Za-z _-]*?)\s+([\d.]+%?)", lead)
    several = []
    for seg in plain.split(";"):
        m = re.fullmatch(r"([A-Za-z][A-Za-z _-]*?)\s+([\d.]+%?)", re.sub(r"\s*\([^)]*\)", "", seg).strip())
        if not m:
            break
        several.append((m.group(1).replace("_", " "), m.group(2)))
    if named and len(several) > 1:
        return {"lead": named.group(2), "what": named.group(1), "rest": inline(plain), "parts": several}
    if named:
        rest = plain[len(lead):].lstrip(";, ") if plain.startswith(lead) else plain
        return {"lead": named.group(2), "what": named.group(1), "rest": inline(rest), "parts": []}
    values = [v.strip() for v in lead.split(" / ")]
    parts = list(zip(dims, values, strict=True)) if dims and len(values) == len(dims) else []
    if " / " in lead:
        # several values at once: don't repeat them, keep their intervals and whatever follows
        head, _, tail = plain.partition(";")
        cis = re.findall(r"\(([^)]*)\)", head)
        ranges = cis and all(re.fullmatch(r"(CI )?[\d.]+\s*[–-]\s*[\d.]+", c) for c in cis)
        rest = "; ".join(x for x in ("CI " + " / ".join(c.removeprefix("CI ") for c in cis) if ranges else "", tail.strip()) if x)
        rest = rest if ranges or not cis else plain
    else:
        rest = plain[len(lead):].lstrip(";, ") if plain.startswith(lead) else plain
    return {"lead": lead, "what": "", "rest": inline(rest), "parts": parts}


def _first_upper(text: str) -> str:
    return text[:1].upper() + text[1:]


def _sentence(text: str) -> str:
    text = _first_upper(text.strip())
    return text if not text or text[-1] in ".!?:" else text + "."


def _headline(rows: list[dict]) -> list[dict]:
    """The rows that stand today: test where a test run exists, without superseded or pre-final ones."""
    rows = [r for r in rows if r["split"] == "test"] or rows
    rows = [r for r in rows if "superseded" not in r["raw_metric"].lower()] or rows
    if any("final headline" in r["raw_metric"] for r in rows):
        rows = [r for r in rows if "(final)" not in r["raw_metric"]] or rows
    return rows


def components() -> list[dict]:
    """registry.yaml entries, with the model / prompt / effort config.yaml currently selects."""
    registry = yaml.safe_load(_read(HERE.parent / "registry.yaml")) or []
    config = yaml.safe_load(_read(HERE.parent / "config.yaml")) or {}
    out = []
    for i, c in enumerate(registry):
        name = c["name"]
        llm = bool(c.get("model_call"))
        versions = sorted(p.stem for p in (ROOT / "prompts" / name).glob("v*")) if llm else []
        out.append({
            "n": i + 1, "name": name, "verb": VERBS.get(name, name.replace("_", " ").capitalize()), "llm": llm,
            "purpose": _first_upper(str(c.get("purpose", ""))).rstrip("."), "input": c.get("input", ""), "output": c.get("output", ""),
            "model": config.get("models", {}).get(name) if llm else None,
            "prompt": config.get("prompts", {}).get(name) if llm else None,
            "effort": config.get("effort", {}).get(name) if llm else None,
            "n_prompts": len(versions), "eval": str(c.get("eval", "")).split()[0],
            "why_metric": WHY_METRIC.get(name, ""),
        })
    return out


def evaluation(names: list[str]) -> dict:
    """The summary table of 01_eval_summary.md, grouped by component, in the docs' own words."""
    rows = _table(_read(EVAL_SUMMARY), "| Component |")
    groups: dict[str, list[dict]] = {n: [] for n in names}
    dims = _dimension_names()
    for r in rows:
        groups.setdefault(r["Component"], []).append({
            "metric": inline(r["Metric"]), "metric_short": inline(_FILE.sub("", r["Metric"]).replace("(D-14)", "").strip()),
            "raw_metric": r["Metric"], "n_short": inline(re.split(r" \(|, ", r["n"])[0]),
            "score": _score(r["Score"], dims), "score_raw": r["Score"], "n_raw": r["n"],
            "verdict_raw": r["Verdict"], "baseline": inline(r["Baseline"]),
            "target": inline(r["Target"]), "target_raw": r["Target"], "n": inline(r["n"]), "split": r["Split"], "verdict": _verdict(r["Verdict"])})
    flat = [r for g in groups.values() for r in g]
    shown = {n: _headline(g) for n, g in groups.items()}
    top = [r for g in shown.values() for r in g]
    board = {}
    for name, g in shown.items():
        if not g:
            continue
        key, label = HEADLINE.get(name, ("", ""))
        head = next((r for r in g if key and key in r["raw_metric"]), None) \
            or next((r for r in g if r["verdict"]["kind"] in ("met", "not")), g[0])
        others = [r["verdict"]["kind"] for r in g if r is not head]
        also = [f"{n} {word}" for word, n in (("met", others.count("met")), ("not met", others.count("not")),
                                                ("reported", len(others) - others.count("met") - others.count("not"))) if n]
        board[name] = {"row": head, "label": label or head["metric_short"], "also": ", ".join(also)}
    return {"groups": groups, "shown": shown, "board": board, "n_rows": len(flat), "n_shown": len(top),
            "met": sum(r["verdict"]["kind"] == "met" for r in top),
            "not_met": sum(r["verdict"]["kind"] == "not" for r in top),
            "splits": sorted({r["split"] for r in flat}),
            "source": EVAL_SUMMARY.relative_to(ROOT).as_posix()}


def agent_setup() -> dict:
    """AGENTS.md hard rules and skill table, and the phase moves logged in docs/crisp-dm-log.md."""
    agents = _read(AGENTS)
    rules = []
    if "## Hard rules" in agents:
        block = agents.split("## Hard rules", 1)[1].split("\n## ", 1)[0]
        rules = [inline(line[2:]) for line in block.splitlines() if line.startswith("- ")]
    skills = [{"when": r["When"], "name": r["Skill"].strip("`")} for r in _table(agents, "| When |")]
    moves = []
    for block in _read(LOG).split("\n## ")[1:]:
        title, _, body = block.partition("\n")
        date, _, what = title.partition(" — ")
        bullets = [ln[2:] for ln in body.splitlines() if ln.startswith("- ")]
        trigger = next((b.split(":", 1)[1].strip() for b in bullets if b.startswith("Trigger:")),
                       bullets[0] if bullets else "")
        moves.append({"date": date.strip(), "what": re.sub(r"\s*\(back-loop[^)]*\)", "", what).strip(),
                      "back": "back-loop" in what, "trigger": inline(_sentence(trigger))})
    def section(title: str) -> list[str]:
        if title not in agents:
            return []
        block = agents.split(title, 1)[1].split("\n## ", 1)[0]
        return [re.sub(r"^(?:- |\d+\. )", "", ln) for ln in block.splitlines() if re.match(r"(?:- |\d+\. )", ln)]

    def lead(text: str) -> Markup:
        """A bullet's bold lead if it has one, else its first sentence."""
        bold = _BOLD.search(text)
        short = bold.group(1) if bold else re.split(r"(?<=[a-z)])[.;:]\s", text, maxsplit=1)[0]
        return inline(_sentence(short.rstrip(".")))

    setup = [{"title": t, "points": [lead(b) for b in section(h)]} for t, h in (
        ("Process", "## Process: CRISP-DM"), ("How to iterate", "## Iterative workflow"),
        ("Hard rules", "## Hard rules"), ("Before saying it is done", "## Before saying a task is done"))]
    for m in moves:
        plain = re.sub(r"[*`]", "", str(m["trigger"].striptags()))
        m["why"] = re.split(r"(?<=[a-z)\d])[.;]\s", plain, maxsplit=1)[0][:150]
    return {"rules": rules, "skills": skills, "moves": moves, "setup": setup,
            "back_loops": [m for m in moves if m["back"]]}


def walkthrough() -> dict | None:
    path = HERE / "walkthrough.json"
    if not path.exists():
        return None
    w = json.loads(path.read_text(encoding="utf-8"))
    r = w["result"]
    config = yaml.safe_load(_read(HERE.parent / "config.yaml")) or {}
    w["prompts_now"] = config.get("prompts", {})
    w["reply_no"] = [d.replace("_", " ") for d, label in (r.get("reply") or {}).get("labels", {}).items() if label == "No"]
    # A call served from the cache costs nothing in that run; show what it cost when it was first made.
    first = w.get("provenance", {}).get("first_call_cost_usd", {})
    w["costs"] = {k: (r.get(k) or {}).get("cost_usd") or first.get(k, 0.0) for k in ("explanation", "reply", "feedback")}
    w["cost"] = sum(w["costs"].values())
    # The profile rule is code, so run today's rule on the stored evidence (deterministic, no LLM call).
    # If the evidence contract has changed since the run was stored, the stored profile stays.
    with contextlib.suppress(ValueError, KeyError, TypeError):
        from tutor_coach.components import profile_aggregator as pa
        w["profile"] = pa.run(pa.Input(tutor_id=w["profile"]["tutor_id"],
                                       drills=[pa.DrillEvidence(**r["evidence"])])).model_dump(mode="json")
    return w


def success_criteria() -> list[Markup]:
    text = _read(ROOT / "docs" / "01_business_understanding" / "02_high_level_requirements.md")
    if "## Success criteria" not in text:
        return []
    block = text.split("## Success criteria", 1)[1].split("\n## ", 1)[0]
    return [inline(_sentence(line[2:])) for line in block.splitlines() if line.startswith("- ")]


def _plain_metric(raw: str) -> str:
    """The metric's name without run bookkeeping: split, 'final', versions, decision ids, file names."""
    t = _FILE.sub("", raw).replace("**", "").replace("*", "")
    t = re.sub(r"\((?:final|selected|drill cases|v\d|DM-|D-\d)[^)]*\)", "", t)
    t = re.sub(r",\s*test\b", "", t)
    t = re.sub(r",\s*(?:scorer|reader)?\s*(?:v\d+\s*·\s*\w+|\w+\s*·\s*v\d+)", "", t)
    t = re.sub(r",\s*(?:(?:fine below the )?[34]0% bar|clean gold)", "", t)
    t = t.replace("needs_work", "needs work").replace('"No"', "“No”")
    return re.sub(r"\s+", " ", t).strip(" ,")


def _plain_target(raw: str) -> str:
    t = re.sub(r"\s*\((?:reported, )?(?:D|DM)-\d+[^)]*\)", "", raw.replace("**", ""))
    t = re.sub(r"^flag\s+", "", t).strip()
    return "none set" if t in ("—", "-", "", "reported only") else t


# What the metrics slides call each result: the statistical name, what it means here, and where its figure is in
# the summary row. (substrings the row's metric must contain, name, meaning, regex on the score cell, part of the target)
METRIC_SPEC: dict[str, dict] = {
    "drill_selector": {
        "why": "A guarantee the code must hold, not a quality score. Random picking is the reference.",
        "rows": [(("coverage",), "Coverage", "Simulated assessments that contain enough drills of every kind.", r"([\d.]+%)", None)]},
    "step_grader": {
        "why": "Not the grader's accuracy: the grader is an exact match. It is how real teachers score, the "
               "reference for reading a tutor's result.",
        "rows": [(("marked correct",), "Agreement of real teachers with the key",
                  "Teachers' own picks that match the step most teachers chose.", r"([\d.]+%)", None)]},
    "explanation_grader": {
        "why": "A false positive gives a good tutor a weakness they do not have; a miss hides a real one.",
        "rows": [(("false penalty", "reviewed"), "False positive rate", "Correct explanations judged “different”.", r"([\d.]+%)", None),
                 (("detection", "reviewed"), "Recall", "Wrong explanations judged “different”.", r"([\d.]+%)", None)]},
    "reply_scorer": {
        "why": "Most labels are “Yes”, and only “No” becomes a weakness, so “No” is the positive class. Precision "
               "comes first: a wrong “No” is shown to the tutor.",
        "rows": [(("f1 of",), "F1", "Per dimension. Positive class: the reply is rated “No”.", None, None)]},
    "feedback_generator": {
        "why": "The text must say what the graders decided, and claim nothing its sources do not back.",
        "rows": [(("verdict consistency",), "Accuracy of the verdicts in the text",
                  "Feedbacks from which a blind reader recovers every verdict.", r"([\d.]+%)", None),
                 (("faithfulness",), "Precision of the claims", "Claims in the text that its sources support.", r"([\d.]+)", None)]},
    "profile_aggregator": {
        "why": "The expert acts on “needs work”: is a flagged weakness real, and is a real one flagged?",
        "rows": [(("flag agreement",), "Accuracy of the flags", "Weakness flags equal to the flags from human labels.",
                  r"flag agreement ([\d.]+)", 0),
                 (("flag agreement",), "False discovery rate of “needs work”",
                  "“Needs work” flags that the human-label profile does not confirm.", r"false needs_work ([\d.]+)", 1)]},
}


def _find(pattern: str, text: str) -> str | None:
    m = re.search(pattern, text.replace("**", ""))
    return m.group(1) if m else None


def _latest_result(component: str, pattern: str) -> dict:
    files = sorted((ROOT / "evals" / "results" / component).glob(pattern))
    return json.loads(files[-1].read_text(encoding="utf-8")) if files else {}


def metrics(names: list[str], ev: dict) -> list[dict]:
    """What the metrics slides show: per component the final test results only, each under its statistical name
    with score, target and verdict, plus the counts the 'how it was measured' pictures need."""
    out = []
    for name in names:
        spec = METRIC_SPEC.get(name, {"why": WHY_METRIC.get(name, ""), "rows": []})
        test = [r for r in ev["shown"].get(name, []) if r["split"] == "test"]
        rows, used = [], []
        for must, stat, means, pattern, part in spec["rows"]:
            row = next((r for r in test if all(k in r["raw_metric"].lower() for k in must)), None)
            if row is None:
                continue
            used.append(row)
            target = _plain_target(str(row["target_raw"]))
            if part is not None and " / " in target:
                target = target.split(" / ")[part]
            kind = row["verdict"]["kind"] if row["verdict"]["kind"] in ("met", "not") else "note"
            rows.append({"stat": stat, "means": means, "parts": row["score"]["parts"] if pattern is None else [],
                         "score": _find(pattern, row["score_raw"]) if pattern else row["score"]["lead"],
                         "target": target, "kind": kind,
                         "label": {"met": "Met", "not": "Not met"}.get(kind, "Reported")})
        text = " ".join(f'{r["score_raw"]} | {r["n_raw"]} | {r["verdict_raw"]}' for r in used)
        facts: dict = {}
        if name == "drill_selector":
            random = _latest_result(name, "*_test_*.json").get("baseline_random", {})
            facts = {"n": _find(r"([\d,]+) assessments", text), **_selection_example()}
            if facts["n"] and random.get("assessments") == int(facts["n"].replace(",", "")):
                facts["random_ok"] = round(random["coverage_rate"] * random["assessments"])
                facts["random_rate"] = f'{100 * random["coverage_rate"]:.1f}%'
        elif name == "step_grader":
            res = _latest_result(name, "*_test_*.json")
            facts = {"n": _find(r"([\d,]+) answers", text), "off": _find(r"all (\d+) marked wrong are one step off", text),
                     "total": res.get("n_teacher_answers"), "wrong": res.get("teacher_answers_marked_wrong"),
                     "drill": next((d for d in _rows("drills_test.jsonl") if len(set(d["teacher_steps"])) > 1), None)}
        elif name == "explanation_grader":
            res = _latest_result(name, "*_test_*_reviewed.json")
            by = res.get("verdicts_by_kind", {})
            same, diff = by.get("heldout", {}), by.get("otherdrill", {})
            if same and diff:
                facts = {"same_ok": same.get("same", 0), "same_bad": same.get("different", 0),
                         "diff_ok": diff.get("different", 0), "diff_bad": diff.get("same", 0)}
            facts["pair"] = _pair_example()
            facts["built"] = res.get("reviewed", {}).get("n_raw")
            facts["kept"] = res.get("reviewed", {}).get("n_kept")
            gone = res.get("reviewed", {}).get("removed", {})
            if same and diff:
                facts["built_same"] = sum(same.values()) + sum(v for k, v in gone.items() if k.startswith("heldout"))
                facts["built_diff"] = sum(diff.values()) + sum(v for k, v in gone.items() if k.startswith("otherdrill"))
        elif name == "reply_scorer":
            split = lambda v: [x.strip() for x in v.split("/")] if v else []
            clean = _reply_result().get("clean", {})
            first = next(iter(clean.values()), {}).get("clean") if clean else None
            facts = {"n": _find(r"([\d,]+) replies", text), "dims": _dimension_names(),
                     "cm": first and {**first, "tn": first["n"] - first["tp"] - first["fp"] - first["fn"]},
                     "kept": split(next((k for k in (_find(r"([\d /]+) of [\d,]+ labels kept", r["n_raw"])
                                                    for r in ev["groups"].get(name, []) if r["split"] == "test") if k), None)),
                     "precision": split(_find(r"precision ([\d. /]+)", text)), "recall": split(_find(r"recall ([\d. /]+)", text)), **_reply_build_example(),
                     "debatable": _debatable_examples()}
            cells = [(float(v), kind, i) for kind in ("precision", "recall") for i, v in enumerate(facts[kind])]
            if cells and len(facts["dims"]) > max(i for *_, i in cells):
                low, kind, i = min(cells)
                facts["weakest"] = {"dim": facts["dims"][i], "kind": kind, "value": facts[kind][i], "i": i, "gap": round(100 * (1 - low))}
        elif name == "feedback_generator":
            facts = {"ok": _find(r"([\d,]+) of [\d,]+", text), "n": _find(r"[\d,]+ of ([\d,]+)", text),
                     "claims": _find(r"([\d,]+) claims", text), "faithful": _find(r"^\s*([\d.]+)", used[-1]["score_raw"]) if used else None,
                     "whole": _find(r"([\d.]+)% of feedbacks fully faithful", text)}
        elif name == "profile_aggregator":
            facts = {"n": _find(r"(\d+) assessments", text), "weaknesses": _find(r"× (\d+) weaknesses", text),
                     "false": _find(r"\((\d+) of \d+", text), "flagged": _find(r"\(\d+ of (\d+)", text), **_profile_example(), **_profile_build_example()}
            rows, facts = _needs_work_rows(rows, facts)
        out.append({"name": name, "why": spec["why"], "rows": rows, "facts": facts})
    return out


def _needs_work_rows(rows: list[dict], facts: dict) -> tuple[list[dict], dict]:
    """The profile's headline as precision and recall of the 'needs work' flag, counted from the recorded flags of the
    test run. The precision target is the summary's false-discovery target turned around; no recall target was set.
    The three-way flag accuracy, with its own target and baseline, moves to the facts."""
    res = _latest_result("profile_aggregator", "*_test_*.json")
    pairs = [(g, q) for a in res.get("assessments", []) for g, q in zip(a["gold_flags"], a["predicted_flags"], strict=True)]
    human = sum(g == "needs_work" for g, _ in pairs)
    system = sum(q == "needs_work" for _, q in pairs)
    both = sum(g == q == "needs_work" for g, q in pairs)
    if len(rows) != 2 or not (human and system):
        return rows, facts
    accuracy, fdr = rows
    limit = _find(r"≤\s*([\d.]+)", fdr["target"])
    facts = {**facts, "accuracy": accuracy, "baseline": res.get("baseline_majority", {}).get("flag_agreement"),
             "baseline_flag": res.get("baseline_majority", {}).get("flag", "").replace("_", " "),
             "both": both, "human": human, "system": system,
             "other": sum(g != q and "needs_work" not in (g, q) for g, q in pairs),
             "opposite": sum({g, q} == {"needs_work", "fine"} for g, q in pairs)}
    new = [{"stat": "Precision of “needs work”", "means": f"Weaknesses the system flags that human labels confirm: {both} of {system}.",
            "parts": [], "score": f"{both / system:.3f}", "target": f"≥ {1 - float(limit):.2f}" if limit else "none set",
            "kind": fdr["kind"], "label": fdr["label"]},
           {"stat": "Recall of “needs work”", "means": f"Weaknesses human labels flag that the system finds: {both} of {human}.",
            "parts": [], "score": f"{both / human:.3f}", "target": "none set", "kind": "note", "label": "Reported"}]
    return new, facts


def _rows(file: str) -> list[dict]:
    path = ROOT / "data" / "processed" / file
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _selection_example() -> dict:
    """The test pool by position of the mistake, and one real assessment drawn from it by the selector."""
    from tutor_coach.components import drill_selector
    pool = _rows("drills_test.jsonl")
    if not pool:
        return {}
    order = ["first", "middle", "late"]
    count = lambda rows: [(p, sum(1 for d in rows if d["error_position"] == p)) for p in order]
    out = drill_selector.run(drill_selector.Input(pool=pool, n=20, seed="presentation"))
    return {"pool": count(pool), "pool_n": len(pool), "picked": [(p, out.per_position.get(p, 0)) for p in order],
            "described": out.described, "minimum": 3, "size": len(out.drill_ids)}


def _profile_example() -> dict:
    """One real test assessment whose two profiles differ in a flag, and the count of equal flags over all of them."""
    res = _latest_result("profile_aggregator", "*_test_*.json")
    items = res.get("assessments", [])
    if not items:
        return {}
    names = [w.replace("no_mistake_", "no ").replace("_", " ") for w in items[0]["gold_rates"] if items[0]["gold_rates"][w] is not None]
    say = lambda f: f.replace("_", " ")
    pick = next((a for a in items if "needs_work" in a["predicted_flags"] and a["gold_flags"] != a["predicted_flags"]), items[0])
    equal = sum(g == q for a in items for g, q in zip(a["gold_flags"], a["predicted_flags"], strict=True))
    cells = sum(len(a["gold_flags"]) for a in items)
    return {"example": {"tutor": pick["tutor"], "rows": [(n, say(g), say(q), g == q) for n, g, q in
                                                          zip(names, pick["gold_flags"], pick["predicted_flags"], strict=False)]},
            "equal": equal, "cells": cells}


def _reply_result() -> dict:
    """The reply scorer's test run with the prompt version in config.yaml."""
    prompt = (yaml.safe_load(_read(HERE.parent / "config.yaml")) or {}).get("prompts", {}).get("reply_scorer", "").split("/")[-1]
    files = sorted(f for f in (ROOT / "evals" / "results" / "reply_scorer").glob(f"*_test_{prompt}_*.json") if "pilot" not in f.name)
    return json.loads(files[-1].read_text(encoding="utf-8")) if files else {}


def _reply_labels() -> tuple[dict, dict, dict]:
    """Per test reply ('dialogue#replier'): the human labels, the scorer's labels, and the blind review's verdict on
    each human label."""
    human = {f'{r["item_id"]}#{x["tutor"]}': x["labels"] for r in _rows("replies_test.jsonl") for x in r["responses"]}
    scorer = {p["item_id"]: p["pred"] for p in _reply_result().get("predictions", []) if p.get("pred")}
    review = {v["item_id"]: v["verdicts"] for v in _rows("reply_label_review_test.jsonl") if v.get("verdicts")}
    return human, scorer, review


def _cells(ids: list[str], labels: dict, review: dict, dim: str) -> list[str]:
    """One mark per reply on one dimension: '1' the label is the weak one ("No"), '0' it is not, 'x' left out
    because the review judged the human label debatable."""
    from tutor_coach.components.profile_aggregator import WEAK_REPLY_LABEL
    from tutor_coach.taxonomy import LabelReview
    clear = LabelReview("clear").value
    return ["x" if (review.get(i) or {}).get(dim) != clear else "1" if labels[i][dim] == WEAK_REPLY_LABEL else "0"
            for i in ids]


def _debatable_examples() -> list[dict]:
    """Real test replies whose human label on one dimension the review judged debatable (so it was left out)."""
    from tutor_coach.taxonomy import LabelReview
    debatable = LabelReview("debatable").value
    keys, names = _dimension_keys(), _dimension_names()
    replies = {(r["item_id"], x["tutor"]): x for r in _rows("replies_test.jsonl") for x in r["responses"]}
    review = {v["item_id"]: v["verdicts"] for v in _rows("reply_label_review_test.jsonl") if v.get("verdicts")}
    out = []
    for (item, tutor), i, why in DEBATABLE_EXAMPLES:
        x = replies.get((item, tutor))
        if x and i < len(keys) and (review.get(f"{item}#{tutor}") or {}).get(keys[i]) == debatable:
            out.append({"reply": " ".join(x["response"].split()), "tutor": tutor, "dim": names[i],
                        "label": x["labels"][keys[i]], "why": why})
    return out


def _reply_build_example() -> dict:
    """One real test dialogue with its eight replies: the human labels and the scorer's as 1 / 0 / left out."""
    human, scorer, review = _reply_labels()
    dims = _dimension_keys()
    items = _rows("replies_test.jsonl")
    if not (items and scorer and review and dims):
        return {}

    def table(item: dict) -> list[dict]:
        rows = []
        for x in item["responses"]:
            i = f'{item["item_id"]}#{x["tutor"]}'
            if i not in scorer:
                return []
            a = [_cells([i], human, review, d)[0] for d in dims]
            b = [_cells([i], scorer, review, d)[0] for d in dims]
            rows.append({"replier": x["tutor"], "human": a, "scorer": b})
        return rows

    def telling(rows: list[dict]) -> bool:
        cells = [(a, b) for r in rows for a, b in zip(r["human"], r["scorer"], strict=True)]
        return (bool(rows) and sum(a == "x" for a, _ in cells) in (1, 2, 3) and sum(a == "1" for a, _ in cells) >= 5
                and sum(a != b for a, b in cells) in (1, 2))

    rows = next((t for t in map(table, items) if telling(t)), None) or table(items[0])
    return {"dialogue": rows, "dialogues": len(items), "repliers": len(items[0]["responses"]), "letters": [d[0] for d in _dimension_names()]}


def _profile_build_example() -> dict:
    """How the profile's test set is built, on one real assessment: the replier grid, then per reply weakness the
    twenty replies' marks under human labels (A) and under the scorer's labels (B), the rate, its interval, the two
    lines (fine bar, needs-work rate) and the flag. Uses the component's own interval and flag rule."""
    from tutor_coach.components import profile_aggregator as pa
    human, scorer, review = _reply_labels()
    res = _latest_result("profile_aggregator", "*_test_*.json")
    sets = _rows("profile_assessments_test.jsonl")
    dims, names = _dimension_keys(), _dimension_names()
    if not (sets and scorer and review and res.get("assessments")):
        return {}
    recorded = {a["assessment_id"]: a for a in res["assessments"]}
    def shows(a: dict, both: bool) -> bool:
        """A needs-work flag that both profiles give (when asked for), next to a flag on which they differ."""
        g, q = recorded[a["assessment_id"]]["gold_flags"], recorded[a["assessment_id"]]["predicted_flags"]
        agreed = any(x == y == "needs_work" for x, y in zip(g, q, strict=True))
        return g != q and (agreed if both else "needs_work" in q)

    pick = next((a for a in sets if shows(a, True)), None) or next((a for a in sets if shows(a, False)), sets[0])
    ids = [f'{d}#{pick["tutor"]}' for d in pick["item_ids"]]
    bar = res.get("bar", pa.CONFIG["profile"]["bar"])
    needs = res.get("needs_work_rate", pa.CONFIG["profile"]["needs_work_rate"])
    least = res.get("min_occurrences", pa.CONFIG["profile"]["min_occurrences"])

    def side(labels: dict, dim: str) -> dict:
        cells = _cells(ids, labels, review, dim)
        k, n = cells.count("1"), len(cells) - cells.count("x")
        lo, hi = pa.wilson(k, n)
        return {"cells": cells, "k": k, "n": n, "rate": round(100 * k / n), "lo": round(100 * lo, 1), "hi": round(100 * hi, 1),
                "flag": pa.flag(k, n, (lo, hi), bar, needs, least).value.replace("_", " ")}

    rows = [{"name": name, "a": side(human, d), "b": side(scorer, d)} for d, name in zip(dims, names, strict=True)]
    tutors = list(dict.fromkeys(a["tutor"] for a in sets))
    per = len(sets) // len(tutors)
    size = len(pick["item_ids"])
    n_dialogues = len(_rows("replies_test.jsonl"))
    return {"build": {"tutor": pick["tutor"], "rows": rows, "bar": round(100 * bar), "needs": round(100 * needs), "least": least, "tutors": tutors, "per": per, "size": size,
                      "at": int(pick["assessment_id"].rsplit("_", 1)[1]), "dialogues": n_dialogues, "left": n_dialogues - per * size,
                      "replies": res.get("n_replies")}}


def _pair_example() -> dict | None:
    """One real 'same' pair and one real 'different' pair from the explanation grader's gold (dev split), for the
    walkthrough drill: a teacher's note against the other teacher's, and a note taken from another drill."""
    w = HERE / "walkthrough.json"
    path = ROOT / "data" / "processed" / "explanation_refs_dev.jsonl"
    if not (w.exists() and path.exists()):
        return None
    want = json.loads(w.read_text(encoding="utf-8"))["drill"]["drill_id"]
    items = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    mine = [i for i in items if i.get("drill_id") == want]
    same = next((i for i in mine if i["kind"] == "heldout"), None)
    other = next((i for i in mine if i["kind"] == "otherdrill"), None)
    if not (same and other):
        return None
    return {"same": {"note": same["explanation"], "refs": same["references"]},
            "other": {"note": other["explanation"], "refs": other["references"]}}


def _short(v, limit: int = 88, keep: int = 3, full: tuple[str, ...] = (), key: str = ""):
    """A copy of a JSON value fit for a slide: long strings cut with an ellipsis, long lists cut to `keep` items."""
    if isinstance(v, dict):
        return {k: _short(x, limit, keep, full, k) for k, x in v.items()}
    if isinstance(v, list):
        if key in full or len(v) <= keep + 1:
            return [_short(x, limit, keep, full, key) for x in v]
        return [*(_short(x, limit, keep, full, key) for x in v[:keep]), f"… {len(v) - keep} more"]
    if isinstance(v, float):
        return round(v, 6)
    if isinstance(v, str) and key not in full and len(v) > limit:
        return v[:limit].rsplit(" ", 1)[0] + " …"
    return v


def _json(v, hot: tuple[str, ...] = (), **kw) -> Markup:
    """A JSON value as slide HTML: keys in bold, and every node whose key is in `hot` (the ones the slide is
    about) wrapped in <mark>, line by line, from its key to the end of its value."""
    text = json.dumps(_short(v, **kw), indent=2, ensure_ascii=False)
    def flat(m: re.Match) -> str:
        one = "[" + re.sub(r"\s*\n\s*", " ", m.group(1)).strip() + "]"
        return one if len(one) <= 64 else m.group(0)
    lines = re.sub(r"\[([^\[\]{}]*)\]", flat, text).split("\n")
    marked, i = set(), 0
    while i < len(lines):
        m = re.match(r'(\s*)"([^"]+)":', lines[i])
        end = i
        if m and m.group(2) in hot:
            if lines[i].rstrip().endswith(("{", "[")):   # the value runs to the closing bracket at the same indent
                end = next(j for j in range(i + 1, len(lines)) if re.fullmatch(re.escape(m.group(1)) + r"[}\]],?", lines[j]))
            marked.update(range(i, end + 1))
        i = end + 1
    out = []
    for n, line in enumerate(lines):
        html = re.sub(r"^(\s*)(&#34;[^&]*?&#34;):", r"\1<b>\2</b>:", str(escape(line)))
        if n in marked:
            html = re.sub(r"^(\s*)(.*?)(,?)$", r"\1<mark>\2</mark>\3", html)
        out.append(html)
    return Markup("\n".join(out))


def io_examples() -> dict[str, dict]:
    """What goes into and comes out of each component for the walkthrough drill, as JSON. Fields follow each
    component's Input and Output models; values are the recorded ones. A value in ‹angle marks› stands for
    something too large to print (the drill pool) or printed on an earlier slide (another component's output)."""
    w = walkthrough()
    if not w:
        return {}
    d, a, r = w["drill"], w["answer"], w["result"]
    pool = ROOT / "data" / "processed" / "drills_dev.jsonl"
    n_pool = sum(1 for line in pool.read_text(encoding="utf-8").splitlines() if line.strip()) if pool.exists() else None
    row = {"drill_id": d["drill_id"], "steps": d["steps"], "teacher_steps": d["teacher_steps"],
           "accepted_step": d["accepted_step"], "teacher_descriptions": d["teacher_descriptions"]}
    profile = dict(w["profile"])
    shown = [x for x in profile["weaknesses"] if x["occurrences"]] or profile["weaknesses"][:1]
    profile["weaknesses"] = [*shown[:1], f'… {len(profile["weaknesses"]) - 1} more']
    return {
        "drill_selector": {
            "in": _json({"pool": f"‹{n_pool} dev drills›", "n": len(w["selection"]["drill_ids"]), "seed": "‹the tutor's id›",
                         "exclude": "‹drills this tutor has already seen›", "min_per_position": 3}, hot=("pool", "min_per_position")),
            "out": _json(w["selection"], hot=("per_position", "described"))},
        "step_grader": {
            "in": _json({"drill": row, "tutor_step": a["step"]}, limit=70, hot=("accepted_step", "tutor_step")),
            "out": _json(r["step"], hot=("verdict",))},
        "explanation_grader": {
            "in": _json({"item_id": d["drill_id"], "problem": d["problem"], "steps": d["steps"], "accepted_step": d["accepted_step"],
                         "explanation": a["explanation"], "references": d["teacher_descriptions"],
                         "reference_solution": d.get("reference_solution")}, limit=70, full=("explanation", "references"),
                        hot=("explanation", "references")),
            "out": _json(r["explanation"], full=("rationale",), hot=("verdict",))},
        "reply_scorer": {
            "in": _json({"item_id": d["drill_id"], "reply": a["reply"], "problem": d["problem"], "steps": d["steps"],
                         "student_explanation": d.get("student_explanation"), "reference_solution": d.get("reference_solution")},
                        limit=70, full=("reply",), hot=("reply",)),
            "out": _json(r["reply"], full=("rationale",), hot=("labels",))},
        "feedback_generator": {
            "in": _json({"drill": "‹the drill, as for component 2›", "step": "‹output of component 2›",
                         "tutor_explanation": a["explanation"], "explanation": "‹output of component 3›",
                         "tutor_reply": a["reply"], "reply": "‹output of component 4›"}, full=("tutor_explanation", "tutor_reply"),
                        hot=("step", "explanation", "reply")),
            "out": _json({k: v for k, v in r["feedback"].items() if k != "sections"}, full=("text",), hot=("text",))},
        "profile_aggregator": {
            "in": _json({"tutor_id": profile["tutor_id"], "drills": [r["evidence"]], "bar": profile["bar"],
                          "needs_work_rate": profile["needs_work_rate"],
                          "min_occurrences": profile["min_occurrences"]}, hot=("shown", "needs_work_rate", "min_occurrences")),
            # the three settings are echoed in the output; printed once, on the input side
            "out": _json({("bar, needs_work_rate, min_occurrences" if k == "bar" else k): ("‹as in the input›" if k == "bar" else v)
                          for k, v in profile.items() if k not in ("needs_work_rate", "min_occurrences")}, hot=("rate", "flag"))},
    }


def _label_shares() -> list[dict]:
    """How MRBench's human labels are spread, per dimension, over every reply we use (all splits)."""
    counts: dict[str, dict[str, int]] = {}
    for file in ("replies_fewshot.jsonl", "replies_dev.jsonl", "replies_test.jsonl"):
        for item in _rows(file):
            for r in item["responses"]:
                for k, v in r["labels"].items():
                    counts.setdefault(k, {}).setdefault(v, 0)
                    counts[k][v] += 1
    out = []
    for key, name in zip(_dimension_keys(), _dimension_names(), strict=True):
        c = counts.get(key, {})
        total = sum(c.values())
        if total:
            out.append({"name": name, "n": total, "yes": c.get("Yes", 0) / total, "some": c.get("To some extent", 0) / total,
                        "no": c.get("No", 0) / total})
    return out


def data_examples() -> dict:
    """One real record from each dataset, read from data/processed (dev split): a StepVerify drill with its
    teachers' annotations, and an MRBench dialogue with three of its human-rated replies."""
    def rows(file: str):
        path = ROOT / "data" / "processed" / file
        if path.exists():
            with path.open(encoding="utf-8") as fh:
                yield from (json.loads(line) for line in fh if line.strip())

    w = HERE / "walkthrough.json"
    want = json.loads(w.read_text(encoding="utf-8"))["drill"]["drill_id"] if w.exists() else None
    drill = None
    for d in rows("drills_dev.jsonl"):
        drill = drill or d
        if d["drill_id"] == want:
            drill = d
            break

    item_id, repliers = MRBENCH_EXAMPLE
    item = next((i for i in rows("replies_dev.jsonl") if i["item_id"] == item_id), None)
    mrbench = None
    if item:
        history = item["history"]
        problem = history.split("The question is:", 1)[-1].split("\n Student:", 1)[0].strip()
        solution = history.split("\n Student:", 1)[-1].split("\n Tutor:", 1)[0]
        lines = [ln.strip() for ln in solution.splitlines() if ln.strip()]
        dims = _dimension_names()
        mrbench = {"shares": _label_shares(), "item_id": item_id, "problem": problem, "solution": lines[:-1], "answer": lines[-1] if lines else "",
                   "later_turns": history.count("\n Tutor:") + history.count("\n Student:") - 1,
                   "n_replies": len(item["responses"]), "dims": dims,
                   "meanings": [{"name": d, "asks": a, "no": n} for d, (a, n) in zip(dims, DIMENSION_MEANINGS, strict=True)],
                   "replies": [{"tutor": r["tutor"], "text": r["response"], "labels": list(zip(dims, (r["labels"][k] for k in _dimension_keys()), strict=True))}
                               for name in repliers for r in item["responses"] if r["tutor"] == name]}
    return {"drill": drill, "mrbench": mrbench}


def _dimension_keys() -> list[str]:
    tax = yaml.safe_load(_read(ROOT / "data" / "taxonomy.yaml")) or {}
    return next((v["dimensions"] for v in tax.values() if isinstance(v, dict) and "dimensions" in v), [])


def demo() -> dict | None:
    """The rehearsed demo run: who to start as, and the five answers with what the system said."""
    path = HERE / "demo_cases.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def context() -> dict:
    comps = components()
    names = [c["name"] for c in comps]
    ev = evaluation(names)
    return {"components": comps, "evaluation": ev, "metrics": metrics(names, ev), "data": data_examples(), "io": io_examples(), "agent": agent_setup(),
            "walk": walkthrough(), "demo": demo(), "criteria": success_criteria(), "n_llm": sum(c["llm"] for c in comps)}
