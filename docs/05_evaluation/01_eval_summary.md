# Evaluation summary

One row per component metric. Produced with the `component-eval` skill; results files in `evals/results/<component>/`. All S1 numbers below are on **dev** (simulated tutors, `s1_dev_v3`); the frozen test split has not been touched.

```bash
uv run python -m evals.run drill_selector
uv run python -m evals.run reasoning_parser [--model M] [--limit N]
uv run python -m evals.run profile_aggregator      # uses the latest full parser result
uv run python -m evals.run feedback_generator      # template vs LLM, scored by the feedback judge
uv run python -m evals.run feedback_judge          # judge vs your ratings (needs evals/human/feedback_ratings.jsonl)
```

| Component | Metric | Score | Baseline | Target | n | Split | Verdict |
|---|---|---|---|---|---|---|---|
| drill_selector | Assessments covering every graded type ≥ 3× | **1.00** (min 5 per type) | 0.106 (20 random drills) | 1.00 | 500 assessments | dev | Meets |
| reasoning_parser (v3) | Macro-F1, tutor's believed error type | **0.969** (CI 0.949–0.987) | keyword 0.677 · minimal prompt v2 0.897 (n=60) · majority 0.27 acc | ≥ 0.70 | 300 | dev (simulated) | Meets — on simulated text only |
| reasoning_parser (v3) | Accuracy on injected answers (belief ≠ truth) | **0.935** (3 of 77 "corrected" to the true type) | — | — | 77 | dev (simulated) | Meets; see note |
| error_grader | False-penalty rate (clean answer graded wrong) | **0.013** | — | ≤ 0.10 | 223 | dev (simulated) | Meets |
| error_grader | Miss rate (injected answer graded correct) | 0.052 | — | — | 77 | dev (simulated) | — |
| profile_aggregator | Top-1 weakness vs planned | **0.867** (CI 0.667–1.0) | perfect parser 0.867 | ≥ 0.80 | 15 personas | dev (simulated) | Point estimate meets; CI does not confirm |
| profile_aggregator | Top-1 weakness vs realized | **1.00** | — | — | 15 personas | dev (simulated) | Meets |
| profile_aggregator | Top-3 hit rate (weak personas) | 1.00 | — | — | 12 | dev (simulated) | — |
| profile_aggregator | False weakness on competent personas | **0.00** | — | ≤ 0.20 | 3 | dev (simulated) | Meets (n tiny) |
| feedback_generator (v1, Haiku) | Verdict consistency | 0.983 (57/58) | template 1.00 | 100% | 58 | dev (simulated) | Below target — uncalibrated judge |
| feedback_generator (v1, Haiku) | Faithfulness (no unsupported claim) | **0.534** (CI 0.41–0.67) | template 1.00 | ≥ 0.90 | 58 | dev (simulated) | Below target — uncalibrated judge |
| feedback_generator (v1, Haiku) | Helpful = yes | 0.517 (CI 0.40–0.66) | template 0.00 (58/58 "partly") | above template | 58 | dev (simulated) | Above template — uncalibrated judge |

The feedback_generator rows come from an LLM judge (Opus 5.5, `feedback_judge/v1`) that is **not yet calibrated** against human ratings — they are working numbers for iteration, not results. All other S1 rows are judge-free.

## drill_selector

Stratifying is what makes coverage work: misinterpret is only 16 of 167 gradable dev drills, so 20 random drills include ≥ 3 of every type in only 10.6% of assessments. With 5 per type, every one of 500 seeded assessments covers all types; 500 distinct drill sets, no shortfall.

## reasoning_parser

### Prompt iteration (AGENTS.md iterative workflow)

`v1` was first written in full (definitions + 4 rules) before the iterative rule existed; it was then rebuilt from a minimal prompt, one element per version, each driven by the previous version's failures. Same model (Sonnet 5.5, effort low) and same items throughout.

| Version | Change | n=60 macro-F1 | n=300 macro-F1 | Kept? | Evidence |
|---|---|---|---|---|---|
| v2 | Task + labels only | 0.897 (0.81–0.966) | — | baseline | 6 of 7 failures were label meaning: "guess" read as literal random guessing, unfinished work not seen as right-idea |
| v3 | + label definitions | 0.983 (0.943–1.0) | **0.969** (0.949–0.987) | **yes** | fixed all 6; only remaining n=60 failure is a simulation-drift item |
| v4 | + "choose the cause the tutor commits to" | — | 0.967 (0.947–0.986) | no | targeted v3's 3 mixed-cause failures on n=300: fixed 1, broke 2 |
| v1 (original) | definitions + 4 rules (belief-not-truth, conversation for reference, meaning-not-keywords, commitment) | 0.983 | 0.978 (0.959–0.993) | not selected | 3 items better than v3, 0 worse — not significant (overlapping CIs), and not reproduced by the one rule aimed at them |

**Selected: v3** (`config.yaml` → `prompts.reasoning_parser`). The label definitions are what matter; the rules add nothing measurable on simulated answers, and v3 is 26% cheaper per call (869 vs 1,176 input tokens). Run-to-run sampling can't be fixed (current models reject `temperature`), so 1–3 item differences between versions are within noise. Rule 1 (classify the belief, not the truth) showed no effect here — v1 and v3 make the same 3 "corrections", all simulation-drift items — and is the first candidate to re-test on the human-written sample, where tutors' text is messier. Cost of the iteration: $1.52 (v2, v3, v4 runs).

The numbers below are for v3 (the selected version).

Model choice (4.1): Sonnet 5.5 and Opus 5.5 on the same stratified 60 dev answers — Sonnet macro-F1 0.983 (CI 0.943–1.0), Opus 0.974 (CI 0.927–1.0). Intervals overlap, so neither is better; Sonnet chosen at half the cost ($0.20 vs $0.39 per 60). Haiku excluded because it generated the simulated tutors. Effort `low`; server-side refusal fallback on (no fallback was triggered: all calls served by the requested model).

Full dev (Sonnet 5.5, prompt v3), confusion matrix (rows = believed type, columns = parsed):

| | guess | misinterpret | careless | right-idea | unclear |
|---|---|---|---|---|---|
| guess | 74 | 0 | 0 | 0 | 0 |
| misinterpret | 0 | 71 | 1 | 0 | 0 |
| careless | 0 | 0 | 81 | 0 | 0 |
| right-idea | 1 | 4 | 2 | **64** | 2 |

9 of 10 errors are right-idea beliefs. Two kinds: simulation drift (below, also seen with v1) and mixed-cause answers that v1's rules handled (e.g. `P01:c_3025f1e7241b`, "*didn't realize I wanted the reasoning in words … method mostly fine, they just stopped before explaining*" → v3 misinterpret, gold right-idea).

Failure examples from the v1 run (the same items fail under v3):
- `P06:c_494b71209ff5` — tutor told to believe right-idea wrote "*just slipped on the times table fact for 9 times 8*"; parsed **careless**. The text describes a slip; the parser is right and the gold is off.
- `P08:c_785a586cb2d6` — "*may have pictured a playground with curvy or uneven edges … thinking about the real world instead of the straight-sided shape*"; parsed **misinterpret**. Again the text matches the parsed label.
- `P03:c_f9f7c9cb34ad` — "*probably wants to be done and just said yes … but maybe they have most of the steps right*"; parsed **unclear**. Two causes with equal weight — arguably correct per the prompt's rule.

**Why not higher:** in 5 of 7 errors the simulated tutor (Haiku) did not express the belief it was given — it drifted toward the cause actually visible in the conversation, and the parser read the text correctly. All 3 "corrections to the true type" are such drift cases. The simulation's realization for right-idea beliefs is therefore ≈ 93%, lower than the 20/20 spot-check suggested; true parser accuracy is at or above the reported number. **Why so high at all:** simulated answers are clean, single-cause texts (documented upper bound). The real test is the human-written sample (`evals/human/s1_tutor_answers.jsonl`, not yet filled in) — this score must not be reported as real-world parser accuracy.

## error_grader

Deterministic membership in the experts' accepted labels. False-penalty 0.013: 3 of 223 clean answers were parsed to a non-accepted label — the mixed-cause answers above (0.000 with the v1 prompt). Miss rate 0.052 (4 of 77 injected answers graded correct) comes entirely from parser outputs on drifted simulated texts (see above), not from the grading rule. Unit tests cover contested items, unclear and parser failure.

## profile_aggregator (end to end)

Pipeline: real parser output → grader → aggregator, per persona; also run on the gold beliefs ("perfect parser").

- **vs realized: 15/15.** Parser errors changed no profile — each weakness is carried by ≥ 3 misdiagnoses, and the parser's 7 errors were spread across personas.
- **vs planned: 13/15 = 0.867,** exactly the perfect-parser ceiling. The 2 misses are design-level: P11's planned misinterpret weakness (rate 0.65) fired on only 2 of 5 drills → correctly reported as "none"; P12's secondary weakness fired more often than its main one → right-idea reported. With 5 drills per type, a 0.5–0.65 tendency is not reliably visible.
- **Why the target is not yet confirmed:** 15 personas give a CI of 0.667–1.0, whose lower end is below 0.80. More simulated personas would narrow it (≈ $0.07 per 300 answers to generate, ≈ $0.80 to parse).
- Competent personas: 0/3 got a weakness (P14 had 2+2 misdiagnoses — below k = 3, so "none", as intended).

## feedback_generator

Output = headline (copied from the grader's verdict) + explanation + the expert's reply (copied). Only the explanation is generated, so the verdict and the expert answer can't be wrong by construction. Items: 58 simulated answers stratified by verdict (28 correct, 28 wrong, all 2 unclear), with the selected parser's real output. Scored by the judge on verdict consistency, faithfulness (any unsupported or contradicting claim → unfaithful), helpfulness (yes / partly / no). Judge cost $0.88; generation $0.008.

| Version | Change | Verdict consistency | Faithful | Helpful yes | Kept? | Evidence |
|---|---|---|---|---|---|---|
| template/v1 | deterministic: verdict + plain-language labels | 1.00 | 1.00 | 0.00 (all "partly") | baseline | faithful by construction; never engages with the tutor's reasoning |
| v1 (Haiku 5.5) | task + inputs only | 0.983 | **0.534** (0.41–0.67) | 0.517 (0.40–0.66) | **current** | see failure patterns below |
| v2 (Haiku 5.5) | + what feedback should contain (tutor's own evidence; experts' evidence when wrong; suggest only real gaps) | 1.00 | 0.621 (0.50–0.74) | 0.293 (0.19–0.41) | no | targeted patterns 1 and 3: faithful 14 fixed / 9 broken (within noise); helpful-yes 18 lost / 5 gained, because concrete next-time tips mostly disappeared. Remaining failures shift to endorsing the tutor's speculation as "well supported" and math slips (e.g. 23/8 again) |

**Failure patterns in v1** (27 unfaithful of 58, read by hand from the judge's rationales):
1. *Redundant advice that misrepresents the tutor* — "to strengthen it, note X" where the tutor already said X (e.g. `P11:c_c5f5b1a74feb`, `P09:c_6b721f2aa4ad`). The prompt doesn't say what feedback should contain, so the model always adds a "to improve" tip and invents a gap.
2. *Math slips and invented facts* — "23/8 checks out" (true sum 24/8, `P06:c_0c1b039cbb1d`); "the tens digit" for a hundreds-digit slip (`P10:c_73bc0c6e5f9e`); a minutes/seconds mix-up that can't produce 44 (`P09:c_d6b5a092748d`).
3. *Critiquing what the tutor never wrote* — e.g. their follow-up question, which the generator isn't given (`P13:c_7373106e0859`).
4. Possibly judge strictness — `P07:c_a3d1cd22b975` was failed for one unhedged statement. Calibration will show whether the judge is too strict.

**After v2:** v2 trades helpfulness for a faithfulness gain that is within noise, so it is dropped (ties → simpler). In both versions most unfaithful items are on *correct* verdicts (v2: 9 of 28), where the model goes beyond the label match and judges the tutor's whole reasoning — which needs math the model gets wrong. Candidates for the next single change: the model (Sonnet 5.5 on v1; addresses math slips) or narrowing the scope (explain why the experts' label fits; don't assess the rest of the tutor's reasoning). Cost so far for this component: $1.38.

**Next step (before v2):** (a) rate `evals/human/feedback_ratings.jsonl` so the judge can be calibrated (until then 0.534 may be off in either direction); (b) one element at a time, chosen from the patterns: pattern 1 points to a prompt element (what feedback should and shouldn't contain), pattern 2 to the model (Sonnet). Headline/expert-reply split already applies the "decompose into small steps" idea; routing by verdict isn't supported by the data (faithful 17/28 correct vs 13/28 wrong — CIs overlap).
