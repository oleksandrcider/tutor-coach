---
version: 1
slug: "src-tutor-coach-app-templates"
primary_target: "src/tutor_coach/app/templates"
related_targets: ["src/tutor_coach/app/static"]
---

# Surface: tutor-coach web app (slice S1)

Scope: tutor pages (start/resume, drill, feedback, tutor profile) and expert pages (tutor list, profile with evidence, evidence drill). Mode: Operate. Desktop/laptop first; phone width must not break. Course-demo first.

Audience and job: a novice maths tutor answers ~20 drills (first wrong step, what is wrong, reply) and reads feedback; an expert reviews the profile and checks the evidence. Constraints: 0-based step numbers; rationale for experts only; reply stored, not graded until S2; dev drills only.

Unresolved: reply score slot (S2); real tutor names (none exist yet).

## Direction contract

THESIS: Each drill is set like a worked problem on a two-colour maths textbook page, and the margin is where judgement happens. Refuses the LMS default of a card holding a radio list of steps.

OWN-WORLD: Cool off-white paper (#f3f4f1), near-black ink (#16181d), one spot ink, reflex blue (#2b3a9e), with a pale spot tint (#e3e6f3) for selection and the top bar in solid spot. Verdict colours (red #b3261e, green #1e7a46) appear only on verdicts. Literata for the problem and student text; Schibsted Grotesk for UI and big tabular step numbers. Square corners, 2px ink rules open sections, 1px hairlines between rows, ruled boxes for solutions.

STORY: The tutor sees the problem and steps at once, marks a step, writes two short answers, and on submit reads the teachers' verdict in the same margin with their words beside it; the expert sees which weakness leads and drills into the tutor's own answers.

FIRST VIEWPORT: Spot-ink top bar (product, Assessment/Expert nav, tutor). Under it a station strip of 20 ticks with "Drill 7 of 20". Left 2/3: problem in Literata 24px, then the solution as rows hanging off a 72px gutter of 34px spot-ink step numbers with a margin column at right. Right 1/3: the three numbered questions and the Submit button.

FORM: assigned direction, position 4 of my grounded list; seed:1e4f5f1d03dca1b4. Signature move: the margin bracket — picking a step draws a spot-ink SVG bracket in the margin; on feedback the margin carries the teachers' count and the tutor's mark (solid = teachers' step, struck = wrong pick). Raises: verdict beside its proof; state by form as well as colour; verdict colours only on verdicts; current drill owns the screen with a compact station strip; one fixed 0-100% scale for weakness rates; expert evidence as a dense grid of coded drill cells.

FINISH: unreviewed and undocumented is unfinished; this build ends with the finish review, the verdict, DESIGN.md, and every shipping raster carrying its provenance
