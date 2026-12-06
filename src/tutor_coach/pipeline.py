"""Pipeline: one drill, or one assessment, end to end. Plain Python, no agent framework (project plan).

run_drill:       tutor's answer -> step_grader -> explanation_grader (only when the step is the teachers' and a
                 teacher described the mistake) -> reply_scorer (when a reply was written; the drill as context,
                 D-10) -> feedback_generator -> diagnosis and reply evidence for the profile
run_assessment:  run_drill for every answered drill -> profile_aggregator

Each run is one trace: a parent span ("drill" / "assessment") with the component spans nested under it.
The reply scorer was evaluated with MRBench dialogues as context; its accuracy in the drill framing used here
was not measured (the D-10 check was skipped, 2026-12-06).
"""

from __future__ import annotations

from pydantic import BaseModel

from tutor_coach.components import explanation_grader as eg
from tutor_coach.components import feedback_generator as fg
from tutor_coach.components import profile_aggregator as pa
from tutor_coach.components import reply_scorer as rs
from tutor_coach.components import step_grader as sg
from tutor_coach.taxonomy import StepVerdict
from tutor_coach.tracing import span


class Answer(BaseModel):
    """What the tutor submits for one drill (D-5)."""
    drill_id: str
    step: int
    explanation: str
    reply: str = ""


class DrillResult(BaseModel):
    step: sg.Output
    explanation: eg.Output | None
    reply: rs.Output | None = None          # None when no reply was written (or stored before S2)
    feedback: fg.Output
    evidence: pa.DrillEvidence


def run_drill(drill: dict, answer: Answer, tutor_id: str = "anonymous") -> DrillResult:
    if answer.drill_id != drill["drill_id"]:
        raise ValueError(f"answer for {answer.drill_id} given to drill {drill['drill_id']}")
    with span("drill", drill["drill_id"], tutor_id=tutor_id) as rec:
        step = sg.run(sg.Input(drill=drill, tutor_step=answer.step))
        explanation = None
        if step.verdict == StepVerdict.correct and drill["teacher_descriptions"]:
            explanation = eg.run(eg.Input(item_id=drill["drill_id"], problem=drill["problem"], steps=drill["steps"],
                                          accepted_step=drill["accepted_step"], explanation=answer.explanation,
                                          references=drill["teacher_descriptions"],
                                          reference_solution=drill["reference_solution"]))
        reply = None
        if answer.reply.strip():
            reply = rs.run(rs.Input(item_id=drill["drill_id"], reply=answer.reply.strip(), problem=drill["problem"],
                                    steps=drill["steps"], student_explanation=drill.get("student_explanation"),
                                    reference_solution=drill.get("reference_solution")))
        feedback = fg.run(fg.Input(drill=drill, step=step, tutor_explanation=answer.explanation,
                                   explanation=explanation, tutor_reply=answer.reply.strip(), reply=reply))
        evidence = pa.evidence(feedback)
        rec.update(step_verdict=step.verdict.value, explanation_verdict=feedback.explanation_verdict
                   and feedback.explanation_verdict.value, evidence=evidence.shown)
        return DrillResult(step=step, explanation=explanation, reply=reply, feedback=feedback, evidence=evidence)


def run_assessment(tutor_id: str, drills: list[dict], answers: list[Answer]) -> tuple[list[DrillResult], pa.Output]:
    by_id = {d["drill_id"]: d for d in drills}
    with span("assessment", tutor_id, n_answers=len(answers)) as rec:
        results = [run_drill(by_id[a.drill_id], a, tutor_id) for a in answers]
        profile = pa.run(pa.Input(tutor_id=tutor_id, drills=[r.evidence for r in results]))
        rec.update(top_weakness=profile.top_weakness)
        return results, profile
