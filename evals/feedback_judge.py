"""LLM judge for feedback (used by evals/feedback_generator.py) and its calibration against human ratings.

Scores one feedback on three labels (DM-5): verdict_consistent, faithful, helpful (yes / partly / no).
Calibration (judge-calibration skill): `uv run python -m evals.run feedback_judge` runs the judge on the items
in evals/human/feedback_ratings.jsonl that the user has rated, and reports agreement (accuracy, Cohen's kappa;
weighted kappa for helpful) and the confusion per label. Until then, judge scores are "uncalibrated".
"""

from __future__ import annotations

import json
from collections import Counter
from typing import Literal

from pydantic import BaseModel
from sklearn.metrics import cohen_kappa_score, confusion_matrix

from evals.common import ROOT, read_jsonl, save_result
from tutor_coach.components import feedback_generator as fg
from tutor_coach.llm import CONFIG, LLMError, load_prompt, model_for, structured_call

PROMPT_VERSION = CONFIG["prompts"]["feedback_judge"]
HUMAN_FILE = ROOT / "evals" / "human" / "feedback_ratings.jsonl"
HELPFUL = ["no", "partly", "yes"]
LABELS = ("verdict_consistent", "faithful", "helpful")


class JudgeOutput(BaseModel):
    rationale: str
    verdict_consistent: bool
    faithful: bool
    helpful: Literal["yes", "partly", "no"]


def judge_message(inp: fg.Input, headline: str, feedback: str) -> str:
    return f"{fg.user_message(inp)}\n\nFeedback shown to the tutor:\n{headline}\n{feedback}"


def judge(inp: fg.Input, headline: str, feedback: str, model: str | None = None,
          prompt_version: str | None = None) -> dict:
    model = model or model_for("feedback_judge")
    pv = prompt_version or PROMPT_VERSION
    try:
        res = structured_call(model=model, prompt_version=pv, system=load_prompt(pv),
                              user=judge_message(inp, headline, feedback), output_model=JudgeOutput, effort="low",
                              max_tokens=2000)
    except LLMError as e:
        return {"judge_error": str(e), "judge_model": model, "judge_prompt": pv}
    return {**res.output.model_dump(), "judge_model": res.model, "judge_prompt": pv, "judge_cost_usd": res.cost_usd}


def _rated(rows: list[dict]) -> list[dict]:
    return [r for r in rows if all(r["ratings"].get(k) is not None for k in LABELS)]


def run(split: str = "dev", model: str | None = None, prompt: str | None = None, **_) -> dict:
    if not HUMAN_FILE.exists() or not (rated := _rated(read_jsonl(HUMAN_FILE))):
        raise SystemExit(f"no human ratings yet — fill in {HUMAN_FILE.relative_to(ROOT)} (guide: evals/human/README.md)")
    preds = []
    for r in rated:
        j = judge(fg.Input(**r["input"]), r["headline"], r["feedback"], model=model, prompt_version=prompt)
        preds.append({"rating_id": r["rating_id"], "human": r["ratings"], "judge": j})
    ok = [p for p in preds if "judge_error" not in p["judge"]]
    agreement = {}
    for k in LABELS:
        h = [str(p["human"][k]).lower() for p in ok]
        m = [str(p["judge"][k]).lower() for p in ok]
        labels = HELPFUL if k == "helpful" else ["false", "true"]
        agreement[k] = {
            "accuracy": round(sum(a == b for a, b in zip(h, m, strict=True)) / len(ok), 3),
            "kappa": round(cohen_kappa_score(h, m, labels=labels, weights="linear" if k == "helpful" else None), 3),
            "human_spread": dict(Counter(h)), "judge_spread": dict(Counter(m)),
            "confusion": {"labels": labels, "rows_human_cols_judge": confusion_matrix(h, m, labels=labels).tolist()},
        }
    result = {"component": "feedback_judge", "split": split, "judge_model": model or model_for("feedback_judge"),
              "judge_prompt": prompt or PROMPT_VERSION, "n_rated": len(rated), "n_judged": len(ok),
              "agreement": agreement, "interpretation": "kappa < 0.4 weak, 0.4-0.6 moderate, > 0.6 good",
              "predictions": preds}
    result["path"] = str(save_result("feedback_judge", split, result["judge_prompt"].split("/")[1], result))
    print(json.dumps(agreement, indent=2))
    return result
