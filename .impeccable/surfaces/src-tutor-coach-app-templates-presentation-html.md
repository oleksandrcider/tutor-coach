---
version: 1
slug: "src-tutor-coach-app-templates-presentation-html"
primary_target: "src/tutor_coach/app/templates/presentation.html"
related_targets: ["src/tutor_coach/app/presentation.py"]
---

# Surface: Presentation (course demo deck)

Scope: `/presentation` inside the tutor-coach app. Mode: Read, presented live. Redesigned 2026-12-06 at the user's request from a long scrolling page into a slide deck: one screen per slide, swipe or arrow keys to move, everything on a slide visible without scrolling; content that does not fit goes to a new slide.

Audience and job: a course grader watching a ≤10-minute recorded video; the presenter talks over each slide. Order fixed by the user: business idea, data (with real examples from both datasets), scope and out of scope, system understanding, working prototype, metrics, AI coding assistant (how it is set up first, then findings). Metrics: test split only, without saying so on every row; per component the metric, why that metric, score, target, verdict; no other text.

Constraints: content read from the repo's own files when the page loads (registry, config, eval summary, AGENTS.md, CRISP-DM log, data files); no invented numbers; no API key; verdict red and green stay reserved for verdicts on a tutor's answer, so metric verdicts use ink, spot and shape. Without JavaScript the slides stack as a readable page.

Unresolved: none.

## Direction contract

THESIS: A deck set on the app's own textbook page: every slide is one ruled sheet at a fixed 1440×900 size, scaled to the window, so the recording always shows a whole sheet. Refuses title-plus-bullets slides: each slide shows the thing itself (a real drill, a real rated reply, the diagram, the table of results).

OWN-WORLD: Unchanged from the app. Cool paper, near-black ink, reflex blue as the only spot ink, Literata for anything a person wrote (problems, student steps, teacher notes, tutor replies), Schibsted Grotesk for the system, square corners, 2px ink rules, 1px hairlines, spot numerals in the gutter for real sequences only.

STORY: The grader hears the business problem, sees what the two datasets actually contain, learns what is in and out of scope, follows six components and one real answer through them, sees how to run the prototype and what five prepared answers show, reads one table of results per three components with the reason for each metric, then sees how the coding agent was set up and where it had to be corrected.

FIRST VIEWPORT: Slide 1 fills the window. Top left, the statement in 64px grotesk over a serif lede. Below, three ruled columns: the problem, today's practice, the goal. Along the bottom edge, the section rail (seven sections, current one marked), slide count, previous and next.

FORM: Slide deck, seed: none (pinned) "it should be designed as presentation. I mean, I should swipe to the right, and the screen should change to the next one. All the information should be present on a single screen." Signature interaction: the sheet turn, a short horizontal slide between sheets driven by arrow keys, swipe, the rail and the URL hash. Motion grammar: one 260ms ease-out translate on the incoming and outgoing sheet; nothing else moves; none with reduced motion.

FINISH: unreviewed and undocumented is unfinished; this build ends with the finish review, the verdict, DESIGN.md, and every shipping raster carrying its provenance
