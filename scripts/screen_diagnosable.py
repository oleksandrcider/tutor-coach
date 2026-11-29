"""Screen drills: can a tutor tell what the student got wrong from the shown context alone? (data report Q14)

Phase-3 back-loop for slice S1: BRIDGE histories are 4 turns and experts likely saw more, so some drills can't
be diagnosed. The screen sees exactly what the drill shows (lesson topic + history) — never expert labels or
replies. It runs on two models; agreement between them is reported, and the user spot-checks a sample.

    uv run python scripts/screen_diagnosable.py [--split dev] [--models claude-haiku-5-5,claude-sonnet-5-5]
"""

from __future__ import annotations

import argparse
import json
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Literal

from pydantic import BaseModel

from tutor_coach.llm import CONFIG, LLMError, load_prompt, structured_call

ROOT = Path(__file__).resolve().parents[1]
PROCESSED = ROOT / "data" / "processed"
PROMPT_VERSION = CONFIG["prompts"]["diagnosability_screen"]
CONTENT_FREE = {"done", "yes", "no", "ok", "okay", "idk", "i don't know", "yeah", "yep", "nope", "k", "?"}


class Screen(BaseModel):
    what_is_wrong: str
    label: Literal["diagnosable", "not_diagnosable"]


def drill_text(d: dict) -> str:
    convo = "\n".join(f"{t['speaker'].capitalize()}: {t['text']}" for t in d["history"])
    return f"Lesson topic: {d['lesson_topic']}\n\nConversation (last line is the student's answer):\n{convo}"


def rules(d: dict) -> dict:
    """Deterministic signals to compare with the screen."""
    student_turns = [t for t in d["history"] if t["speaker"] == "student"]
    last = d["history"][-1]["text"].strip().lower().rstrip(".!")
    return {
        "only_student_message": len(student_turns) == 1,
        "content_free_answer": last in CONTENT_FREE,
        "question_right_before": d["history"][-2]["speaker"] == "tutor" and "?" in d["history"][-2]["text"],
        "expert_said_diagnose": any(a["error_type"] == "diagnose" for a in d["annotations"]),
    }


def screen(d: dict, model: str) -> dict:
    try:
        res = structured_call(model=model, prompt_version=PROMPT_VERSION, system=load_prompt(PROMPT_VERSION),
                              user=drill_text(d), output_model=Screen, effort="low", max_tokens=1500)
    except LLMError as e:
        return {"label": "error", "what_is_wrong": str(e), "cost_usd": 0.0}
    return {**res.output.model_dump(), "cost_usd": res.cost_usd}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", default="dev", choices=["fewshot", "dev"])   # test: only after the filter is chosen
    ap.add_argument("--models", default="claude-haiku-5-5,claude-sonnet-5-5")
    args = ap.parse_args()
    models = args.models.split(",")
    drills = [json.loads(x) for x in (PROCESSED / f"bridge_{args.split}.jsonl").read_text().splitlines()]
    drills = [d for d in drills if d["diagnosis_gradable"]]
    jobs = [(d, m) for d in drills for m in models]
    with ThreadPoolExecutor(max_workers=8) as pool:
        outs = list(pool.map(lambda j: screen(*j), jobs))
    by = {(d["conv_id"], m): o for (d, m), o in zip(jobs, outs, strict=True)}
    rows = []
    for d in drills:
        s = {m: by[(d["conv_id"], m)] for m in models}
        labels = {s[m]["label"] for m in models}
        rows.append({"conv_id": d["conv_id"], "primary_error_type": d["primary_error_type"],
                     "lesson_topic": d["lesson_topic"], "history": d["history"], **rules(d),
                     "screen": {m: {"label": s[m]["label"], "what_is_wrong": s[m]["what_is_wrong"]} for m in models},
                     "agreed": labels.pop() if len(labels) == 1 else "disagree",
                     "prompt_version": PROMPT_VERSION})
    out = PROCESSED / f"diagnosability_{args.split}.jsonl"
    out.write_text("".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in rows), encoding="utf-8")
    print(json.dumps({"n": len(rows), "agreed": Counter(r["agreed"] for r in rows),
                      "per_model": {m: Counter(r["screen"][m]["label"] for r in rows) for m in models},
                      "cost_usd": round(sum(o["cost_usd"] for o in outs), 4), "out": str(out.relative_to(ROOT))},
                     indent=1, default=dict))


if __name__ == "__main__":
    main()
