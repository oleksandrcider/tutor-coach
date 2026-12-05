"""Eval for step_grader (DM-2). Deterministic; correctness is by construction (unit tests).

What the eval adds, on real answers — every teacher annotation of a split's drills, treated as a tutor answer:
- how often a real teacher would be marked wrong under D-6 (the minority-teacher rate) and how far off they are;
  this is the price of the strict majority rule, reported as the requirements ask
- naive-strategy baselines (always the first step, always the second-to-last, a random step): a tutor who
  guesses should score clearly below the teachers
"""

from __future__ import annotations

import random
from collections import Counter

from evals.common import PROCESSED, SEED, bootstrap_ci, read_jsonl, save_result
from tutor_coach.components import step_grader as sg
from tutor_coach.taxonomy import StepVerdict


def accuracy(drills: list[dict], pick) -> float:
    return round(sum(sg.run(sg.Input(drill=d, tutor_step=pick(d))).verdict == StepVerdict.correct
                     for d in drills) / len(drills), 3)


def run(split: str = "dev", **_) -> dict:
    drills = read_jsonl(PROCESSED / f"drills_{split}.jsonl")
    answers = [(d, t) for d in drills for t in d["teacher_steps"]]
    outs = [sg.run(sg.Input(drill=d, tutor_step=t)) for d, t in answers]
    correct = [o.verdict == StepVerdict.correct for o in outs]
    wrong = [o for o in outs if o.verdict == StepVerdict.wrong]
    rng = random.Random(SEED)
    result = {
        "component": "step_grader", "split": split, "n_drills": len(drills), "n_teacher_answers": len(answers),
        "consistent_with_key": all(o.verdict == (StepVerdict.correct if o.tutor_step == o.accepted_step
                                                 else StepVerdict.wrong) for o in outs),
        "teacher_answers_marked_correct": round(sum(correct) / len(correct), 3),
        "teacher_answers_marked_correct_ci95": bootstrap_ci(lambda s: sum(s) / len(s), correct),
        "teacher_answers_marked_wrong": len(wrong),
        "wrong_within_one_step": sum(abs(o.distance) == 1 for o in wrong),
        "wrong_distance": dict(sorted(Counter(o.distance for o in wrong).items())),
        "baselines_accuracy": {
            "always_first_step": accuracy(drills, lambda d: 0),
            "always_second_to_last": accuracy(drills, lambda d: max(0, len(d["steps"]) - 2)),
            "random_step": accuracy(drills, lambda d: rng.randrange(len(d["steps"]))),
        },
        "model": None, "prompt_version": None,
    }
    result["path"] = str(save_result("step_grader", split, "det", result))
    return result
