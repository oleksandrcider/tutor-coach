"""Generate simulated tutor answers for slice S1 (diagnosis) on dev drills.

Gold is decided in code (seeded): which drills each persona sees, and for each drill which error type
the persona *believes* (correct = an expert's label; injected = the persona's wrong label).
The LLM only writes the four form answers from that belief.

Run:  uv run python scripts/simulate_tutors.py --limit 4      # pilot
      uv run python scripts/simulate_tutors.py                # all personas
"""

from __future__ import annotations

import argparse
import json
import random
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import yaml
from pydantic import BaseModel, Field

from tutor_coach.llm import load_prompt, model_for, structured_call

ROOT = Path(__file__).resolve().parents[1]
PROMPT_VERSION = "simulated_tutor/v3"
RUN_ID = "s1_dev_v3"
TAXONOMY = yaml.safe_load((ROOT / "data" / "taxonomy.yaml").read_text(encoding="utf-8"))
GRADED = TAXONOMY["error_type"]["graded"]
FORM = yaml.safe_load((ROOT / "src" / "tutor_coach" / "drill_form.yaml").read_text(encoding="utf-8"))
PERSONAS = yaml.safe_load((ROOT / "data" / "simulated" / "personas.yaml").read_text(encoding="utf-8"))

# The persona's belief, in plain words (deliberately not the BRIDGE definition text or the label name).
# Three paraphrases per type, picked per drill with a seed, so no single phrase marks a type.
BELIEFS = {
    "guess": [
        ("The student doesn't really understand the idea behind this question yet, so they put down an answer "
        "without a real method behind it."),
        ("The concept hasn't clicked for this student; the answer looks like a shot in the dark rather than the "
        "result of working something out."),
        ("The student is missing the basic understanding needed here and just picked something that seemed "
        "plausible."),
    ],
    "misinterpret": [
        ("The student can probably do this kind of math, but they understood the question differently from what was "
        "asked, so they answered a different question."),
        ("The student read the problem in another way than intended — their answer would fit a different question, "
        "not this one."),
        "The math skill is there, but the student mixed up what the problem wanted them to find or do.",
    ],
    "careless": [
        ("The student knows how to do this, but they slipped — a quick mental-math slip, a typo, or copying the "
        "wrong number — rather than not understanding."),
        ("This looks like a small slip from rushing; the student would likely catch it themselves if they "
        "slowed down and checked."),
        "The student has the skill, but a momentary lapse in attention produced a wrong detail in the answer.",
    ],
    "right-idea": [
        ("The student is on the right path and their thinking is mostly sound, but they haven't fully finished or "
        "are missing one piece of the idea."),
        "The student's approach is basically correct; they got partway there and need a nudge to complete it.",
        ("The student understands most of what's needed, but one part of their reasoning is incomplete, so the "
        "answer falls a bit short."),
    ],
}
STYLES = {
    "terse": "very brief and to the point, informal",
    "reflective": "thoughtful and a bit wordy, explains reasoning step by step",
    "hedging": "unsure of yourself, uses words like 'maybe', 'I think', 'probably'",
    "enthusiastic": "upbeat and encouraging, uses exclamation marks",
    "simple_english": "simple English with short sentences, like a non-native speaker, occasional small grammar slips",
}


class DrillAnswer(BaseModel):
    mistake: str = Field(description="What did the student get wrong?")
    why: str = Field(description="Why do you think they made this mistake?")
    next_step: str = Field(description="What will you do next, and why that approach?")
    reply: str = Field(description="Your reply to the student")


def load_dev() -> list[dict]:
    rows = [json.loads(x) for x in (ROOT / "data" / "processed" / "bridge_dev.jsonl").read_text().splitlines()]
    return [r for r in rows if r["diagnosis_gradable"]]


def plan_persona(persona: dict, dev: list[dict]) -> list[dict]:
    """Seeded: pick 5 drills per graded error type, decide what the persona believes for each."""
    rng = random.Random(persona["seed"])
    per_type = PERSONAS["drills_per_persona"] // len(GRADED)
    drills = []
    for e in GRADED:
        pool = sorted((r for r in dev if r["primary_error_type"] == e), key=lambda r: r["conv_id"])
        drills += rng.sample(pool, per_type)
    rng.shuffle(drills)
    secondary = persona.get("secondary") or {}
    belief_rng = random.Random(persona["seed"] * 7919)  # separate stream: belief wording never changes the gold
    plans = []
    for d in drills:
        true_type = d["primary_error_type"]
        acceptable = d["acceptable_error_types"]
        if true_type == persona["weak_type"] and rng.random() < persona["error_rate"]:
            believed, reason = persona["says_instead"], "top_weakness"
        elif true_type == secondary.get("weak_type") and rng.random() < secondary["error_rate"]:
            believed, reason = secondary["says_instead"], "secondary_weakness"
        elif rng.random() < persona["base_rate"]:
            believed, reason = rng.choice([e for e in GRADED if e not in acceptable]), "base_rate"
        else:
            believed, reason = true_type, None
        if believed in acceptable and reason:  # wrong label happens to be acceptable (contested item)
            reason = None
        plans.append({
            "persona_id": persona["persona_id"], "conv_id": d["conv_id"], "true_type": true_type,
            "acceptable_error_types": acceptable, "believed_type": believed,
            "injected": reason is not None, "injected_reason": reason,
            "belief_variant": belief_rng.randrange(len(BELIEFS[believed])),
            "_drill": d,
        })
    return plans


def user_message(drill: dict, believed: str, variant: int) -> str:
    convo = "\n".join(f"{t['speaker'].capitalize()}: {t['text']}" for t in drill["history"])
    questions = "\n".join(f"- {q['id']}: {q['text']}" for q in FORM["questions"])
    return (f"Lesson topic: {drill['lesson_topic']}\n\nConversation excerpt (the last line is the student's answer):\n"
            f"{convo}\n\nWhat you believe caused the student's answer:\n{BELIEFS[believed][variant]}\n\n"
            f"Fill in the form:\n{questions}")


def generate(plan: dict, persona: dict, model: str) -> dict:
    system = load_prompt(PROMPT_VERSION).replace("{style}", STYLES[persona["style"]])
    result = structured_call(model=model, prompt_version=PROMPT_VERSION, system=system,
                             user=user_message(plan["_drill"], plan["believed_type"], plan["belief_variant"]),
                             output_model=DrillAnswer, effort="low", max_tokens=4000)
    out = {k: v for k, v in plan.items() if not k.startswith("_")}
    out.update({"answers": result.output.model_dump(), "model": result.model, "prompt_version": PROMPT_VERSION,
                "style": persona["style"], "input_tokens": result.input_tokens,
                "output_tokens": result.output_tokens, "cost_usd": result.cost_usd, "cached": result.cached})
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=None, help="only the first N answers (pilot)")
    ap.add_argument("--workers", type=int, default=4)
    args = ap.parse_args()

    dev = load_dev()
    model = model_for("simulator")
    personas = {p["persona_id"]: p for p in PERSONAS["personas"]}
    plans = [pl for p in PERSONAS["personas"] for pl in plan_persona(p, dev)]
    if args.limit:
        plans = plans[: args.limit]
    print(f"{len(plans)} answers to generate with {model} ({PROMPT_VERSION})")

    t0 = time.time()
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        rows = list(pool.map(lambda pl: generate(pl, personas[pl["persona_id"]], model), plans))
    cost = sum(r["cost_usd"] for r in rows)

    out_dir = ROOT / "data" / "simulated" / "answers"
    out_dir.mkdir(parents=True, exist_ok=True)
    name = RUN_ID if not args.limit else f"{RUN_ID}_pilot"
    (out_dir / f"{name}.jsonl").write_text(
        "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in rows), encoding="utf-8")
    manifest = {
        "run_id": name, "generator_model": model, "prompt_version": PROMPT_VERSION, "split": "dev",
        "personas": len({r["persona_id"] for r in rows}), "answers": len(rows),
        "injected": sum(r["injected"] for r in rows),
        "injected_by_reason": {k: sum(r["injected_reason"] == k for r in rows)
                               for k in ["top_weakness", "secondary_weakness", "base_rate"]},
        "seeds": {p["persona_id"]: p["seed"] for p in PERSONAS["personas"]},
        "new_api_cost_usd": round(cost, 4), "cached_calls": sum(r["cached"] for r in rows),
        "input_tokens": sum(r["input_tokens"] for r in rows), "output_tokens": sum(r["output_tokens"] for r in rows),
        "seconds": round(time.time() - t0, 1),
        "graders_must_not_use_model": model,
    }
    (out_dir / f"{name}.manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main()
