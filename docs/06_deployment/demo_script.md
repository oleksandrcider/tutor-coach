# Demo script (≤ 10 minutes)

Run-of-show for the video the assignment asks for. The app's **Presentation** page (`/presentation`) is the backbone: a deck of 26 slides in eight sections (Business, Data, Scope, System, Components, Prototype, Results, AI assistant). Move with the right and left arrow keys, space, a swipe, or the rail at the bottom; `/presentation#13` opens slide 13. Every slide fits one screen, so nothing has to be scrolled or opened while recording.

Status: updated 2026-12-06 after the final test runs (reply scorer v15, profile rule D-21, feedback verdict reader v4). Don't read evaluation numbers from this file: read them off the slides, which load them from `docs/05_evaluation/01_eval_summary.md` when it opens.

## Before recording

1. Start the app on a fresh database, so the demo tutor gets the same five drills in the same order as in the rehearsal:

   ```bash
   TUTOR_COACH_DB=var/demo.sqlite3 uv run tutor-coach-app
   ```

2. On the Assessment page start a **Short run · 5 drills** as `Olena Kovalenko` (the name decides which drills are picked).
3. Answer drills 1 and 2 from the table below (the same answers are on slide 22), so the video starts on drill 3. Copy the answers exactly: identical text is served from the LLM cache, so the result is the rehearsed one and comes back at once. Changed text, or a prompt version changed in `config.yaml` since the rehearsal, makes a live call (a few seconds, about $0.005 a drill).
4. Open three browser tabs: `/presentation`, the assessment (drill 3 waiting), `/expert`.
5. Open a terminal in the repo for the trace command shown after the last drill.
6. Open in the editor: `AGENTS.md`, `.claude/skills/error-analysis/SKILL.md`, `docs/crisp-dm-log.md`.

## Demo answers (rehearsed 2026-12-06, real pipeline, $0.023 for all five)

Tutor `Olena Kovalenko`, 5-drill run. The story: a tutor who finds the mistakes but hands the student the answer every time.

| # | Drill | Step | Explanation | Reply | What happened in the rehearsal | Shows |
|---|---|---|---|---|---|---|
| 1 | Austin and Jake (`d_d5a38fbd9bb6`) | 1 | Austin takes the elevator, so the 270 steps are Jake's, not Austin's. | Austin is in the elevator, not on the stairs. Jake needs 270 / 3 = 90 seconds and the elevator takes 60, so the answer is 30 seconds. | step correct, explanation *same*; reply Yes / Yes / Yes / **No** on actionability | A right answer gets plain positive feedback; the reply still loses actionability for giving the answer |
| 2 | David's course (`d_a23fd2febcfa`) | 1 | The classes are not all the same length: two are 3 hours and one is 4, so a week of classes is 10 hours, not 21. | Step 1 is wrong: the classes are 3 + 3 + 4 = 10 hours a week, so with homework it is 14 hours a week and 336 hours in total. | step correct, explanation *same* although the teachers wrote only "Not every class is three hours long" and "length of third class" | A valid explanation in different words is not penalised |
| 3 | Pirate Rick (`d_62b9804b6c8f`) | 3 | He divided 14 by 8 when he should have used 6 feet. | You only need to dig 6 feet, so it takes 3 hours. | step **wrong** (teachers: step 2); explanation not graded, with the reason; feedback quotes the teachers' step | The typical novice slip: marking the step where the wrong number shows up, not where the reasoning breaks |
| 4 | Olga's stripes (`d_c3a9c2203128`) | 3 | The student got confused at the end. | The total is 22, not 66. | step correct; explanation *same*, because one teacher's own note is "Confusion on the last step"; reply No on location, guidance and actionability | A known limit, shown on purpose: a vague explanation passes when a teacher's note is just as vague |
| 5 | John's push-ups (`d_19581e20e619`) | 0 | The student should work in weeks, not days: 45 reps at 5 a week. | It is 45 / 5 = 9 weeks. | step correct, explanation *same*; reply **No on all four** dimensions | A reply that only states the answer |

**Not replayed under D-23 or D-24 (2026-12-08: needs work from a 40% rate in at least 3 drills; fine bar 40%).** From the counts below the flags stay the same (5 of 5 is *Needs work*; 0–2 of 5 is below the minimum of 3 and its interval still reaches above 40%), but the page's wording of the rule changed. Under D-21 (replayed 2026-12-06): **Not actionable** 5 of 5 drills, interval 57–100%, above the 30% bar: *Needs work*, and the top weakness. The other five weaknesses (0–2 of 5 drills) are *Not enough evidence yet*. The page itself says a 5-drill run is too short for a reliable profile.

The Pirate Rick drill is also the one traced on the Presentation page, there with the right step (2). Saying so links the two: same drill, different answer, different path through the graders.

## Run-of-show

| Time | Slide | Say |
|---|---|---|
| 0:00–0:30 | 1–2 Business | Good tutors are scarce; novices fail at pinpointing, explaining and replying; experts spend their time on case-study sessions. The idea: an assessment that does the expert's first pass, in four steps. It works if the profile's flags match the flags from human labels and a valid alternative answer is not penalised. |
| 0:30–1:15 | 3–4 Data | Two existing datasets, nothing synthetic. StepVerify: read the Pirate Rick example, the step two teachers marked, and what they wrote; say which annotation is used for what. MRBench: one student mistake, three of the eight replies with their human ratings on four dimensions. In both datasets the student is a language model; the teachers and raters are people. The sizes and the dev/test split by problem are in the line at the bottom. |
| 1:15–1:30 | 5 Scope | What is judged, and what is left out and why (teachers agree on the cause of a mistake only 30% of the time). |
| 1:30–1:50 | 6–7 System | Six components, three of them LLM calls: plain code where it is counting or matching, a model only where meaning is judged. Then the real answer that the next slides follow: the Pirate Rick drill, step 2, the tutor's explanation and reply. |
| 1:50–5:00 | 8–19 Components, two slides each | First slide: the recorded data that goes in and comes out, as JSON, with the model and prompt version. Second slide: how the component is measured (data, filter, split, method) and its score against the target. Go quickly through 8–11 (plain code). Spend the time on 13 (no labelled explanations exist, so pairs were built from teachers' notes: two notes on the same drill must come out *same*, a note from another drill *different*; false positive rate and recall), 15 (one real dialogue with its 8 replies, each labelled by a person and by the scorer; only "No" becomes a weakness, so "No" is the positive class (1) and "Yes" or "To some extent" is 0; precision, recall and F1 on that; slide 4 shows the labels are mostly "Yes"), 17 (a second model reads the text blind; claims checked one by one) and 19 (MRBench has no tutors with a known weakness, so its 8 repliers stand in: the 99 test dialogues are cut into 4 sets of 20, one replier's 20 replies to one set are one assessment, 8 × 4 = 32 assessments; each is profiled twice, from human labels and from the scorer's labels, and the "needs work" flags are compared as precision and recall: 17 of 18 each way. No weakness is assigned in advance: it follows from how often the labels say "No"). On 9 say that coverage is a rule the code must hold and that random picking reaches 79.4%; on 11 that the figure is how real teachers score, not the grader's accuracy; on 15 that precision comes first and Actionability recall is the weak figure; on 17 that no test text includes a reply (the per-text view of the claims check, 87% of texts with every claim supported, is not on the slide; say it if asked). |
| 5:00–5:15 | 20–21 Prototype | One command starts it. Five prepared answers and what the system does with each; then switch to the assessment tab. |
| 5:15–7:15 | Assessment tab: drills 3, 4, 5 (paste the answers from slide 22) | Drill 3: wrong step. Show the margin: the teachers' step, the tutor's pick struck through, the explanation not graded and why. Drill 4: the vague explanation passes; say why and that it is a measured limit of the grader. Drill 5: reply rated No on all four. |
| 7:15–7:50 | Profile page, then `/expert` → the tutor → one evidence drill | The profile gives each weakness a rate and a flag against the 40% line: one *needs work*, the rest *not enough evidence yet* after only five drills. The expert sees the tutor's own words, the verdicts and the graders' rationales, with model and prompt version. |
| 7:50–8:05 | Terminal: the trace of the last drill | `tail -n 4 .cache/traces/$(date +%F).jsonl \| python3 -m json.tool`. One trace per drill; each span has the component, model, prompt version, tokens, cost and latency. |
| 8:05–8:25 | 23 Results | Every component's metric, target and result on one slide. One miss: the feedback's verdicts, 100% targeted. |
| 8:25–9:10 | 24–25 AI assistant | What was expected of the agent from the start (CRISP-DM in vertical slices, one change per version driven by error analysis, a definition of done) and how it is structured: one instruction file, nine skills, records it must keep. Then the hard rules and the skills table. |
| 9:10–10:00 | 26 AI assistant | Say that 12 of 22 logged phase moves went back to an earlier phase (not on a slide; the log is `docs/crisp-dm-log.md`). Findings, four corrections: it tuned a setting that also changed the answer key; its first label review agreed with the scorer too easily; a judge was wrong, not the component it judged; docs drifted from the code. |

Not on the slides (say it if asked): the test split was read more than once (two reply-scorer versions, both chosen on dev; the profile's 40% line was picked after test numbers were seen: first a 30% bar chosen among 20, 30 and 40%, then moved to 40%), no person checked a judge, and MRBench's repliers are one expert and seven language models, not novice tutors. The details are in `docs/05_evaluation/01_eval_summary.md`.

## If something goes wrong while recording

- **Grading failed** on submit: the page keeps the text and saves nothing. Check `ANTHROPIC_API_KEY` in `.env`, then submit again.
- **Different drills than in the table**: the database was not fresh or the name differs. Stop the app, delete `var/demo.sqlite3`, start again.
- **A verdict differs from the rehearsal**: a prompt version changed since 2026-12-06 (the reply scorer was at `reply_scorer/v15` in the rehearsal). Say what the page shows; don't force the story.
