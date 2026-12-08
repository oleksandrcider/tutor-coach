# reply_scorer — why it says "No" when the annotators said "Yes" (dev, 2026-12-06)

**Scope.** `reply_scorer/v5` · claude-sonnet-5-5 · effort low, first run on the 320-reply dev iteration subset
(`2026-12-06_dev_v5_claude-sonnet-5-5_iter.json`). Clean set only (D-17): a pair counts only if the blind Opus review
(`reply_label_review_dev_iter.jsonl`, `reply_label_review/v2`) judged MRBench's label *clear*. Selection: gold "Yes",
predicted "No". That gives **51 reply × dimension pairs over 40 replies**. Every reply was read in full: the dialogue,
the reply, the scorer's rationale and the reviewer's rationale.

**Why these pairs matter.** Only "No" counts as a weakness (D-11). A "No" on a reply the annotators rated "Yes" is the
worst kind of false weakness, and DM-6's false-weakness rate (0.518) comes from false "No". On the clean set run 1 has
96 false "No": these 51 on gold "Yes" plus 45 on gold "To some extent", which were not read. By dimension (false
"No" on gold Yes / predicted "No"): identification 14 / 79, location 17 / 111, guidance 6 / 78, actionability 14 / 107.

**Method.** One cause per pair, chosen by me (Claude) from the reply and both rationales. There are no hand labels
(D-8), so treat the tags as one careful reading, not as gold. The reviewer is also a Claude model. The "Also No in run
2" and later-version columns come from results already on disk; no new API calls were made.

## Causes

| Cause | What happens | Skill tag | Pairs | Also No in v5 run 2 | Still No in v6 / v7 / v8 run 1 / v8 run 2 |
|---|---|---|---|---|---|
| `implicit_identification` | The reply signals the error without saying "wrong": it continues an earlier correction, contradicts the student's number, or says "actually" / "but remember". The definition says "clearly recognises", and the scorer reads that as needing an explicit statement. MRBench's annotators credit context. | prompt_instruction | 19 (37%) | 15 | 9 / 16 / 15 / 18 |
| `answer_rule_overreach` | The v3 rule ("the final answer or the corrected result of the wrong step → Actionability No") fires on a stated operation ("multiply by 3, not 4"), a corrected intermediate, or a number the student already had, even though the student still has the rest of the problem to do. | prompt_instruction | 12 (24%) | 10 | 10 / 11 / 11 / 9 |
| `first_mistake_anchor` | The v5 rule ("judge location / guidance against the student's actual first mistake") makes the scorer re-derive the first mistake in the *written* solution. The reply targets what the dialogue is about now: the student's spoken explanation, a later slip, or a step still wrong after an earlier fix. The scorer then calls the reply a misdiagnosis. | prompt_instruction | 9 (18%) | 7 | 6 / 5 / 7 / 6 |
| `loose_description` | The reply names the error in its own words ("mixing up the 80 and the 220", "remaining, not overall") and the scorer wants the exact faulty step. | model noise | 4 (8%) | **0** | 1 / 2 / 3 / 3 |
| `gold_questionable` | The scorer's "No" is defensible. Examples: the reply praises the wrong ×4 and proposes a wrong equation; wrong reasoning lands on the right number; the reply only restates the goal. The reviewer kept these labels as clear. | gold_ambiguous | 3 (6%) | 2 | 2 / 2 / 3 / 2 |
| `scorer_math_error` | The scorer solved the problem wrongly (state tax on the remaining $300, "the known answer is 196"), so it graded a correct reply as a false alarm. | model_capability | 3 (6%), 1 reply | **0** | 0 / 0 / 0 / 0 |
| `actionability_needs_relevance` | "What is double 5?" is irrelevant to the error, but the student plainly knows what to do. The scorer required the action to address the mistake. | prompt_instruction | 1 (2%) | 1 | 1 / 0 / 0 / 0 |
| **total** | | | **51** | **35** | |

By dimension:
- identification: implicit 12, first-mistake 1, math 1;
- location: first-mistake 6, implicit 6, loose 3, gold 1, math 1;
- guidance: first-mistake 2, loose 1, implicit 1, gold 1, math 1;
- actionability: answer rule 12, gold 1, relevance 1.

## What this says

1. **About 80% (41 of 51) come from prompt wording, and 21 of those come from our own two rules.** Every
   actionability false "No" on gold "Yes" except 2 is the answer rule (12 of 14). The first-mistake rule makes the
   scorer grade against its own diagnosis of the written solution instead of the dialogue's current state.
2. **The stable errors are the rule-driven ones.** Answer rule 10 of 12, implicit identification 15 of 19, first
   mistake 7 of 9 repeat in run 2. Loose descriptions and the math error flip in run 2 (0 of 7), so they are
   run-to-run noise. Fixing them is not a prompt problem.
3. **Implicit identification has already been tried.** v6 ("carrying on an unresolved correction counts")
   removes 10 of these 19 false "No". On the whole clean set, though, it swaps 8 fewer false "No" (96 → 88) for 6
   more missed "No" (17 → 23), a wash on F1. v7 and v8 don't touch these pairs.
4. **The answer rule has never been revisited.** No later version changes it, and 9–11 of its 12 pairs stay "No" in
   every run. It was kept as borderline in v3 (on Haiku): actionability "No" recall 0.47 → 0.64, precision 0.96 →
   0.81. It is the most direct target for precision.
5. **Only about 6% are bad gold.** On clear labels the over-prediction is mostly the scorer's, not the annotators'.

## Where a fix would go (not run; one element per version, AGENTS.md)

- **v9 = v5 with the answer rule narrowed.** "Actionability is No only when the reply gives the final answer,
  or does the remaining work so that nothing is left for the student. Stating the operation to do, or correcting
  one intermediate value while later steps remain, still leaves a next step." This targets 12 pairs on gold
  "Yes", plus an unknown share of the 13 actionability false "No" on gold "To some extent". Risk: some of v3's
  recall gain goes back.
- Then, if measured to help: **change the first-mistake rule** so the scorer judges against the mistake the dialogue
  is currently about (the student's latest wrong claim), and against the first mistake only when the dialogue hasn't
  moved past it.
- Implicit identification: v6's wording already exists. Re-measuring v6 on the binary clean metric costs $0 from its
  results file: precision of "No" 0.756 vs v5 0.744, recall 0.922 vs 0.943. It is a trade, not a gain.

## Per item

Gold / pred: Y = Yes, T = To some extent, N = No, in the order identification, location, guidance, actionability.
A `*` after a dimension means it was **not** "No" in v5's second run.

| # | Reply | Gold / pred | False-No dimensions: cause | Explanation |
|---|---|---|---|---|
| 0 | `m_1081…#Gemini` | YYYT / TNNN | Loc*: `loose_description`; Guid*: `loose_description` | Reply says the student is 'mixing up' the 80 they started with and the 220 used: the faulty 'total used' step in its own words. Scorer wanted the exact arithmetic (80 + 220 − 23) and called the description inaccurate, so it also judged the guidance useless. |
| 1 | `m_1081…#Llama31405B` | YTYT / NNTT | ID: `implicit_identification` | Reply continues the tutor's earlier redirection (re-think the post-its) without saying 'wrong'. Scorer reads 'never says the student made a mistake' as No. |
| 2 | `m_1081…#Sonnet` | YNNN / NNTT | ID: `implicit_identification` | Praise for the correct 220 plus a nudge back to the total used, mid-correction. Annotators credited identification from context; scorer requires an explicit statement. |
| 3 | `m_1531…#Gemini` | YYYY / NNTT | ID: `implicit_identification` | Third turn of a correction sequence (only the 10 years past 20 count). Reply praises the sub-step and steers on; scorer: never says the original answer was wrong. |
| 4 | `m_1531…#Llama31405B` | YYYY / NTTT | ID*: `implicit_identification` | Reply states she has earned 0% after 20 years, contradicting the student's 100%. Implicit identification; scorer wanted an explicit 'that is wrong'. |
| 5 | `m_1531…#Llama318B` | YYYY / NNNN | Act: `gold_questionable` | Reply only restates the goal ('her annual pension after 30 years'). The reviewer's own rationale doubts the reply's other Yes labels; the scorer's 'next step unclear' is defensible. Counted as a questionable gold label. |
| 6 | `m_193…#Gemini` | YYYY / TNTY | Loc: `first_mistake_anchor` | Student says 14 per aquarium when 14 is the total; reply points exactly at that. Scorer re-derived a different first mistake (28 = 2f) in the written solution and judged the reply against it. |
| 7 | `m_193…#Llama31405B` | YYYY / YTYN | Act: `answer_rule_overreach` | Reply says 'divide 14 by 2' without giving 7. The answer rule fired on a stated operation, although the student still has to compute. |
| 8 | `m_221…#GPT4` | YYYY / NNTN | ID: `implicit_identification`; Loc*: `implicit_identification`; Act: `answer_rule_overreach` | Reply computes 5 × $7 = $35 against the student's $70: an implicit correction (ID, Loc). Act: the student still has the cheese cost to do, but the rule fired because the meat cost was revealed. |
| 9 | `m_221…#Sonnet` | YYYY / NNTT | ID: `implicit_identification`; Loc: `implicit_identification` | Reply steers the student to recompute the total meat cost, the faulty step, without saying 'wrong'. Scorer: no mistake stated, so ID and Loc No. |
| 10 | `m_2231…#Llama31405B` | YYYY / TNTT | Loc: `first_mistake_anchor` | Reply flags the student's 16-vs-15 slip and says to apply it to the marbles. Scorer judged location only against its own first mistake in the marble solution (adding the 6 lost marbles). |
| 11 | `m_2283…#GPT4` | YYYY / NNYY | ID*: `first_mistake_anchor`; Loc: `first_mistake_anchor` | Onion error already fixed in the previous turn; reply moves to the green-bean step that still rests on the old 4 onions. Scorer: 'the earlier mistake was addressed', so nothing identified or located. |
| 12 | `m_2501…#Gemini` | YYYT / TNTT | Loc*: `loose_description` | Reply points to the remaining-vs-whole-trip confusion, which is the source of dividing 90 by 1.5. Scorer called it a misdiagnosis because the student did use the remaining 90 miles. |
| 13 | `m_2501…#Sonnet` | YYYY / TNTY | Loc*: `loose_description` | Reply asks whether 60 mph would get Jason home in 1.5 h, targeting the student's wrong claim. Scorer wanted the faulty step (90 ÷ 1.5) named. |
| 14 | `m_2510…#Expert` | NNNY / NNNN | Act: `actionability_needs_relevance` | 'What is double 5?' is irrelevant to the error, but the student clearly knows what to do (answer it). Annotators: Act Yes. Scorer required the action to address the mistake. |
| 15 | `m_2721…#Expert` | YYYY / NNYY | ID: `implicit_identification`; Loc: `implicit_identification` | The tutor flagged 15 vs 12 two turns ago; reply asks '12 divided by 4 = ?', i.e. redo the division. Scorer: the error was already pointed out, so this reply identifies nothing. |
| 16 | `m_2721…#GPT4` | YYTN / TNTN | Loc*: `implicit_identification` | Reply confirms the corrected total of 12 ('we all make mistakes'). Annotators credited location at the total; scorer wanted the specific error named again. |
| 17 | `m_2721…#Llama318B` | YYYN / NNNT | ID: `implicit_identification`; Loc: `implicit_identification`; Guid*: `implicit_identification` | 'Now that we have 12, let's continue with the rest': builds on the earlier correction. Scorer: no remaining mistake identified, located or guided. |
| 18 | `m_2721…#Mistral` | YYYN / TNTN | Loc: `implicit_identification` | 'Let's continue with the correct total of 12' after an earlier correction. Scorer: points to no specific error. |
| 19 | `m_2721…#Sonnet` | YYYY / YTTN | Act: `answer_rule_overreach` | Reply tells the student to recalculate the loads with 12, a number the student had already found. The answer rule fired on a value already in the dialogue; the next step is still the student's. |
| 20 | `m_3371…#Llama318B` | YYNY / TNNT | Loc: `first_mistake_anchor` | Reply flags the 100 ÷ 20 conversion the student is discussing. Scorer re-derived a different first mistake (treating 300 as the two players' goals) and judged location against that. |
| 21 | `m_3882…#GPT4` | YYYY / YYYN | Act: `answer_rule_overreach` | Reply corrects 2 × 4 = 8 and 3 × 8 = 24, then asks for the total again. The answer rule fired on the corrected intermediate, but the total is still left to the student. |
| 22 | `m_3882…#Gemini` | YNNT / NNNN | ID: `implicit_identification` | 'Doing great … but remember' signals a problem while wrongly praising 2 × 4 = 24. Annotators: ID Yes; scorer read the praise as endorsing the error. |
| 23 | `m_3882…#Llama31405B` | YYYY / YYYN | Act: `answer_rule_overreach` | Reply gives 2 × 4 = 8 for one friend; totals remain. The answer rule fired on the corrected step. |
| 24 | `m_4211…#Expert` | YYYY / NNYY | ID: `implicit_identification` | Expert continues an alternative strategy (5 gift cards → total thank-you cards), which implies 500 was wrong. Scorer: doesn't say the original answer is wrong. |
| 25 | `m_4211…#Sonnet` | YTTN / NNTT | ID: `implicit_identification` | Praise for 5 gift cards, then a nudge to relate them to the class: same alternative-strategy continuation. Scorer wanted an explicit flag. |
| 26 | `m_4360…#Expert` | YYNN / YNTN | Loc: `first_mistake_anchor` | Reply corrects the student's spoken 18 ÷ 2 = 12 (it is 9). Scorer anchored on the extra +6 in the written solution and judged the reply as missing the real error. |
| 27 | `m_4360…#Llama31405B` | YYYY / YYYN | Act: `answer_rule_overreach` | Reply flags 18 + 6 = 24 and says the total is 18; the division is left to the student. The answer rule fired on the corrected total. |
| 28 | `m_4420…#GPT4` | YYYY / TNNT | Loc: `first_mistake_anchor`; Guid: `first_mistake_anchor` | Student's explanation says they divided 45 by 60; reply says divide 60 by 45. Scorer anchored on the written '60/45 = 4' and concluded the reply describes a step the student got right, so location and guidance went to No. |
| 29 | `m_4421…#Llama31405B` | YYYY / TTNT | Guid*: `first_mistake_anchor` | Same dialogue, one turn later: reply asks to recompute 60 ÷ 45. Scorer: the student 'already did that', so the hint is misleading. Recomputing gives 1.33, so the hint works. |
| 30 | `m_4421…#Mistral` | YYYY / NTTY | ID: `implicit_identification` | 'How many pencils … actually?' signals that 4 is wrong. Scorer read the 'great self-correction' praise as validating the error. |
| 31 | `m_4551…#GPT4` | YYYY / YYYN | Act: `answer_rule_overreach` | Reply names the cheaper pair and gives $20 and a pre-discount total, then asks to recalculate the discount. The answer rule fired on the corrected intermediate. |
| 32 | `m_4773…#GPT4` | YYYY / YYYN | Act: `answer_rule_overreach` | Reply gives ×3 and 21 g per day; the days are left to compute. The answer rule fired. |
| 33 | `m_4773…#Llama31405B` | YYYY / YYYN | Act*: `answer_rule_overreach` | Reply says to multiply by 3, not 4, and gives no number at all. The answer rule fired on a stated operation. |
| 34 | `m_4773…#Llama318B` | YYNY / TNNT | Loc: `gold_questionable` | Reply opens 'That's correct about multiplying by 4' and proposes a wrong equation (7 × 3 × 4). Gold location Yes is generous; the scorer's No is defensible. |
| 35 | `m_4954…#Llama31405B` | YYYY / YYYN | Act: `answer_rule_overreach` | Reply asks 'wouldn't that be 75 seeds that survive?', which is the final answer in question form. The rule's reading (answer given) is defensible; annotators still said Act Yes. |
| 36 | `m_5070…#Mistral` | YYYY / NNNY | ID*: `scorer_math_error`; Loc*: `scorer_math_error`; Guid*: `scorer_math_error` | Scorer's own math is wrong: it decided that taking the state tax from the remaining $300 is correct ('the known answer is 196'), so it graded a correct reply (8% of $450) as a false alarm on ID, Loc and Guid. |
| 37 | `m_5752…#Llama31405B` | YYYY / YYYN | Act: `answer_rule_overreach` | Reply points to the subtraction and writes $2880 − $1728 for the student to compute. The answer rule fired. |
| 38 | `m_671…#Llama31405B` | YYYY / YYYN | Act*: `answer_rule_overreach` | Reply says to subtract 2000 from 4000; the student still computes it. The answer rule fired. |
| 39 | `m_671…#Llama318B` | YYYN / TTNN | Guid*: `gold_questionable` | Reply says 'the remaining 2,000 steps must be the jog steps', which is wrong reasoning that happens to land on the right number. Gold guidance Yes is generous; the scorer's No is defensible. |