---
name: tutor-coach
description: Onboarding drills for novice maths tutors, set like a two-colour textbook page where the margin carries the judgement.
colors:
  spot: "#2b3a9e"
  spot-deep: "#1f2a78"
  spot-on: "#d3d8f3"
  tint: "#e3e6f3"
  paper: "#f3f4f1"
  paper-2: "#e9ebe6"
  white: "#fcfcfa"
  on-ink: "#ffffff"
  ink: "#16181d"
  ink-2: "#474b54"
  ink-3: "#62666f"
  rule: "#d2d4ce"
  rule-2: "#b9bcb5"
  right: "#1e7a46"
  right-tint: "#e1efe5"
  wrong: "#b3261e"
  wrong-tint: "#f7e4e1"
typography:
  display:
    fontFamily: "Schibsted Grotesk, system-ui, sans-serif"
    fontSize: "40px"
    fontWeight: 800
    lineHeight: 1.1
    letterSpacing: "-0.03em"
  headline:
    fontFamily: "Schibsted Grotesk, system-ui, sans-serif"
    fontSize: "29px"
    fontWeight: 800
    lineHeight: 1.2
    letterSpacing: "-0.02em"
  headline-weakness:
    fontFamily: "Schibsted Grotesk, system-ui, sans-serif"
    fontSize: "34px"
    fontWeight: 800
    lineHeight: 1.15
    letterSpacing: "-0.02em"
  problem:
    fontFamily: "Literata, Georgia, serif"
    fontSize: "23px"
    fontWeight: 600
    lineHeight: 1.45
    letterSpacing: "-0.005em"
  step-number:
    fontFamily: "Schibsted Grotesk, system-ui, sans-serif"
    fontSize: "34px"
    fontWeight: 800
    lineHeight: 1
    letterSpacing: "-0.02em"
    fontFeature: "tnum"
  title:
    fontFamily: "Schibsted Grotesk, system-ui, sans-serif"
    fontSize: "20px"
    fontWeight: 700
    lineHeight: 1.3
    letterSpacing: "-0.01em"
  title-sm:
    fontFamily: "Schibsted Grotesk, system-ui, sans-serif"
    fontSize: "15px"
    fontWeight: 700
    lineHeight: 1.4
  figure:
    fontFamily: "Schibsted Grotesk, system-ui, sans-serif"
    fontSize: "24px"
    fontWeight: 800
    lineHeight: 1.2
    fontFeature: "tnum"
  body:
    fontFamily: "Schibsted Grotesk, system-ui, sans-serif"
    fontSize: "15px"
    fontWeight: 400
    lineHeight: 1.5
  body-text:
    fontFamily: "Literata, Georgia, serif"
    fontSize: "17px"
    fontWeight: 400
    lineHeight: 1.55
  quote:
    fontFamily: "Literata, Georgia, serif"
    fontSize: "16px"
    fontWeight: 400
    lineHeight: 1.65
  label:
    fontFamily: "Schibsted Grotesk, system-ui, sans-serif"
    fontSize: "12px"
    fontWeight: 700
    lineHeight: 1
    letterSpacing: "0.05em"
  small:
    fontFamily: "Schibsted Grotesk, system-ui, sans-serif"
    fontSize: "13px"
    fontWeight: 400
    lineHeight: 1.5
  code:
    fontFamily: "ui-monospace, SF Mono, Menlo, monospace"
    fontSize: "12px"
    fontWeight: 500
    lineHeight: 1
rounded:
  none: "0px"
spacing:
  s1: "4px"
  s2: "8px"
  s3: "12px"
  s4: "16px"
  s5: "24px"
  s6: "32px"
  s7: "48px"
  s8: "64px"
  gutter: "72px"
  margin: "168px"
components:
  top-bar:
    backgroundColor: "{colors.spot}"
    textColor: "{colors.on-ink}"
    height: "60px"
    padding: "0 48px"
  button-primary:
    backgroundColor: "{colors.ink}"
    textColor: "{colors.on-ink}"
    typography: "{typography.title-sm}"
    rounded: "{rounded.none}"
    padding: "0 22px"
    height: "46px"
  button-primary-hover:
    backgroundColor: "{colors.spot}"
    textColor: "{colors.on-ink}"
  button-primary-active:
    backgroundColor: "{colors.spot-deep}"
  button-primary-busy:
    backgroundColor: "{colors.ink-3}"
  button-ghost:
    backgroundColor: "transparent"
    textColor: "{colors.ink}"
    rounded: "{rounded.none}"
    padding: "0 22px"
    height: "46px"
  button-ghost-hover:
    backgroundColor: "{colors.ink}"
    textColor: "{colors.on-ink}"
  step-chip:
    backgroundColor: "{colors.white}"
    textColor: "{colors.ink}"
    rounded: "{rounded.none}"
    size: "42px"
  step-chip-selected:
    backgroundColor: "{colors.spot}"
    textColor: "{colors.on-ink}"
  text-field:
    backgroundColor: "{colors.white}"
    textColor: "{colors.ink}"
    typography: "{typography.body}"
    rounded: "{rounded.none}"
    padding: "10px 12px"
  step-row:
    backgroundColor: "transparent"
    textColor: "{colors.ink}"
    typography: "{typography.body-text}"
    height: "60px"
  step-row-picked:
    backgroundColor: "{colors.tint}"
  step-row-mine-right:
    backgroundColor: "{colors.right-tint}"
  step-row-mine-wrong:
    backgroundColor: "{colors.wrong-tint}"
  verdict-right:
    backgroundColor: "{colors.right-tint}"
    textColor: "{colors.right}"
    typography: "{typography.label}"
    rounded: "{rounded.none}"
    padding: "5px 8px 5px 6px"
  verdict-wrong:
    backgroundColor: "{colors.wrong-tint}"
    textColor: "{colors.wrong}"
    typography: "{typography.label}"
    rounded: "{rounded.none}"
    padding: "5px 8px 5px 6px"
  verdict-none:
    backgroundColor: "transparent"
    textColor: "{colors.ink-3}"
    typography: "{typography.label}"
    rounded: "{rounded.none}"
    padding: "5px 8px 5px 6px"
  tag-reported:
    backgroundColor: "transparent"
    textColor: "{colors.spot}"
    rounded: "{rounded.none}"
    padding: "4px 6px"
  tag-quiet:
    backgroundColor: "transparent"
    textColor: "{colors.ink-3}"
    rounded: "{rounded.none}"
    padding: "4px 6px"
  drill-cell:
    backgroundColor: "{colors.white}"
    textColor: "{colors.ink}"
    rounded: "{rounded.none}"
    padding: "8px 10px"
  drill-cell-hover:
    backgroundColor: "{colors.tint}"
  answerbox:
    backgroundColor: "{colors.white}"
    textColor: "{colors.ink}"
    rounded: "{rounded.none}"
    padding: "16px 24px"
  rationale:
    backgroundColor: "{colors.tint}"
    textColor: "{colors.ink}"
    rounded: "{rounded.none}"
    padding: "16px 24px"
  frame-note:
    backgroundColor: "{colors.paper-2}"
    textColor: "{colors.ink-2}"
    padding: "12px 16px"
---

# Design System: tutor-coach

## Overview

**Creative North Star: "The Two-Colour Textbook"**

Every screen is set like a page of a two-colour maths textbook: cool off-white paper, near-black ink, and one spot ink (reflex blue) that does all the pointing. A drill is a worked problem: the question in a bookish serif, then the student's solution as numbered rows hanging off a wide gutter of big blue step numbers, with a narrow margin column on the right. The margin is where judgement happens. Picking a step draws a bracket there; after submitting, the same margin carries the teachers' step, how many of them agreed, and where the tutor's pick landed.

The system is dense, flat and quiet. Structure comes from rules, not boxes: a 2px ink rule opens each section, 1px hairlines separate rows, and only things that are themselves documents (the reference solution, teachers' notes, the grader's rationale) sit in ruled boxes. Corners are square everywhere. Colour carries meaning, never decoration: blue says "this is the interface pointing at something", and red and green are reserved for verdicts.

It is an Operate surface, desktop-first: the current drill owns the screen at laptop width, with a compact station strip for the whole assessment above it. Below 1040px everything collapses to one column; below 680px the gutter and margin shrink and the station ticks give way to a text count.

**Key Characteristics:**
- Paper, ink and one spot ink; verdict red and green only on verdicts.
- Literata for what people wrote (problem, solution, explanations, notes); Schibsted Grotesk for interface, labels and every number.
- A 72px gutter of 34px spot-ink step numbers, a 168px judgement margin, and the margin bracket as the signature mark.
- 2px ink rules open sections, 1px hairlines separate rows; square corners; no drop shadows.
- State is shown by form as well as colour: icons, solid versus dashed strokes, filled versus outlined marks.

## Colors

A cool, near-neutral paper-and-ink palette with a single saturated reflex blue, plus a red/green verdict pair that stays out of everything else.

### Primary
- **Reflex Blue** (`spot`): the one spot ink. The top bar's solid field, step numbers in the gutter and in drill cells, question numerals, links, completed station ticks, the selected step chip, the picking bracket, the focus ring, the "Reported" tag and the bars of reported weaknesses.
- **Deep Reflex** (`spot-deep`): pressed and hovered blue (link hover, button active, completed-tick hover) and text set on the pale tint (rationale meta line, text selection).
- **Blue on Blue** (`spot-on`): secondary text on the spot bar (inactive nav, the tutor line).
- **Spot Tint** (`tint`): the pale blue wash of selection: the picked step row, a checked length option, a hovered drill cell, text selection, and the expert-only rationale box.

### Neutral
- **Cool Paper** (`paper`): the page and the html background.
- **Second Paper** (`paper-2`): a recessed layer for the short-run/context frame under the profile headline and the empty track of the rate scale.
- **Writing White** (`white`): surfaces the user writes on or reads as a document: text fields, step chips, teachers' notes, the reference solution box, drill cells.
- **Pure White** (`on-ink`): text and marks on the spot bar and on ink or blue buttons. Used as a literal `#fff` in the stylesheet.
- **Ink** (`ink`): body text, the 2px section rules, the primary button, the current station tick, the teachers' bracket, the overall-rate tick on scales.
- **Ink 2** (`ink-2`): secondary text (8:1 on paper): hints, student explanation, table heads, margin text.
- **Ink 3** (`ink-3`): tertiary text (5.4:1 on paper): placeholders, scale axes, ids, "not graded" and "below rule" states, the busy button, bars of unreported weaknesses.
- **Hairline** (`rule`): 1px row separators, the margin column's left edge, scale borders.
- **Strong Hairline** (`rule-2`): borders of chips, fields, cells and options at rest; dashed slots; future station ticks.

### Verdict
- **Verdict Green** (`right`) on **Green Wash** (`right-tint`): the tutor matched the teachers: "Right step" and "Same mistake" badges, the check mark in drill cells, the tutor's step number in the evidence table, and the row tint plus bracket when the tutor's pick is the teachers' step.
- **Verdict Red** (`wrong`) on **Red Wash** (`wrong-tint`): the tutor did not match: "Not the first wrong step" and "Different mistake" badges, the cross mark, the dashed bracket and row tint on a wrong pick.

### Named Rules
**The One Spot Ink Rule.** Reflex blue is the only chromatic ink outside verdicts. It points (numbers, links, selection, focus, the reported weakness); it never decorates.

**The Verdict-Only Rule.** Red and green appear only on a verdict about the tutor's answer, always with its wash and an icon or stroke style. Neutral states ("not graded", "not scored yet", "below rule") use Ink 3 and dashed or quiet borders, never a third colour.

## Typography

**Display Font:** Schibsted Grotesk (with system-ui, sans-serif), self-hosted variable woff2, weights 400 to 900.
**Body Font:** Literata (with Georgia, serif), self-hosted variable woff2, weights 200 to 900, roman and italic.
**Label/Mono Font:** ui-monospace (SF Mono, Menlo) for drill and tutor ids only.

**Character:** A textbook pairing. Literata sets everything a person wrote (the word problem, the student's steps and explanation, the tutor's answers, the teachers' notes, the reference solution) so content reads as print. Schibsted Grotesk sets the apparatus around it (navigation, questions, verdicts, tables) and every number that has to line up, heavy and tight.

### Hierarchy
- **Display** (800, 40px, 1.1, -0.03em): the home page claim only; 30px under 680px.
- **Headline** (800, 29px, 1.2, -0.02em): page titles (Your profile, a tutor's name, Drill 2 of 5).
- **Headline, weakness** (800, 34px, 1.15): the profile's top weakness, led by a 500-weight Ink 2 "Top weakness:".
- **Problem** (Literata 600, 23px, 1.45, max 60ch): the word problem on a drill; 19px on feedback and expert pages and under 680px.
- **Step number** (800, 34px, 1, tabular, spot): gutter numbers, the "how it works" list, and at 22px the drill-cell and evidence-table positions; 24px under 680px.
- **Title** (700, 20px, 1.3): section headings (Weaknesses, Feedback · drill 1, Start or resume).
- **Title, small** (700, 15px, 1.4): sub-section heads, question labels, button text.
- **Figure** (800, 24px, tabular): the headline facts (Drills, Right step, Overall error rate).
- **Body** (400, 15px, 1.5): interface prose, feedback paragraphs.
- **Body text** (Literata 400, 17px, 1.55): solution steps; teachers' notes and answerbox at 15px; lede at 17px/1.6 in Ink 2, max 62ch.
- **Quote** (Literata italic 400, 16px, 1.65): the student's explanation (Ink 2, max 62ch) and, at 15px, the tutor's own words quoted back.
- **Label** (700, 11 to 12px, 0.04 to 0.06em, uppercase): table heads, verdict badges, tags, and the margin annotations (Your pick, Teachers' step).
- **Small** (400, 13px): hints, strip text, legends, axis-adjacent notes.

### Named Rules
**The Who-Wrote-It Rule.** Serif for anything a student, tutor or teacher wrote; sans for anything the system says. Never set interface chrome in Literata or quoted content in Schibsted Grotesk.

**The Tabular Numbers Rule.** Tabular figures only where numbers line up (step numbers, facts, numeric table cells, scale axes, the strip count, chips); elsewhere proportional, because the face's tabular set also widens punctuation.

## Layout

A 1440px max container with 48px side padding (16px under 680px), under a full-bleed 60px spot bar and, on tutor drill pages, a full-bleed 48px station strip with a 1px hairline beneath.

The working layout is a desk: content column `minmax(0, 1fr)` plus a 420px answer or feedback column, 48px apart, top-aligned; the answer column is sticky 24px from the top. Home uses the same split with a 460px form column and a 64px gap. At 1040px and below the desk becomes one column and the sticky column becomes static.

The worked solution is a three-column grid: a 72px gutter for step numbers, the step text, and a 168px margin column ruled off by a 1px hairline. Rows are at least 60px tall and separated by hairlines. Under 680px the gutter becomes 44px and the margin 104px. The student's explanation hangs in the same gutter, indented under the step text.

Spacing runs on a 4/8 base: 4, 8, 12, 16, 24, 32, 48, 64px. Sections are 48px apart; page heads sit 32px above content. Density is deliberate: tables, cells (`auto-fill, minmax(118px, 1fr)`, 6px gaps) and the margin pack information tightly, with whitespace reserved for section breaks.

## Elevation & Depth

Flat. Depth comes from the paper layers (Paper, Second Paper, Writing White), rules and washes, never from shadows. The only `box-shadow` values in the build are strokes: a 1px spot outer ring that thickens a focused field's border, and a 1px inset spot ring that doubles the border of a highlighted drill cell. The spot bar is a solid field, not a raised one.

### Named Rules
**The Flat Page Rule.** Nothing floats. A surface is distinguished by its paper, its rule or its wash; if a box-shadow appears it is a 1px stroke doubling a border, never a blur or offset.

## Shapes

Square corners throughout (0px radius, also forced on fields). Form comes from rules of two weights: a 2px Ink rule opens every section, answer column, feedback block, table head and profile headline; 1px hairlines (Hairline or Strong Hairline) separate rows and box content. Boxes are reserved for documents and inputs: the reference solution has a 1px Ink border on Writing White, teachers' notes a 1px Hairline, the rationale a 1px spot border on Spot Tint. Dashed borders mean "absent or pending": not-graded badges, the reply-score slot, empty states, unanswered drill cells.

Small square marks recur as information: the station ticks (22 by 6px; the current one 12px tall in Ink), the teachers' tally squares (8px, filled Ink per agreeing teacher), the status squares in the tutor list (filled spot = finished, outlined = in progress).

### Named Rules
**The Two-Weight Rule.** 2px Ink opens, 1px hairline divides. Do not introduce a third rule weight or a coloured rule.

## Components

### Buttons
Blunt ink blocks that turn blue under the hand.
- **Shape:** square (0px), at least 46px tall, 22px side padding, label in 700 15px with an optional trailing arrow icon.
- **Primary:** Ink fill, white label. Hover: Reflex Blue. Active: Deep Reflex. Busy (after submit): Ink 3 with a progress cursor and the label swapped to a busy message.
- **Ghost:** transparent with a 1px Ink border and Ink label; hover fills Ink with a white label. Used for secondary moves (Next drill at the top of feedback, Take another assessment).
- **Transitions:** background 150ms on `cubic-bezier(.16, 1, .3, 1)`.

### Step chips
- **Style:** 42px squares on Writing White with a 1px Strong Hairline border, the step number in 700 17px tabular. The real radio input is visually hidden.
- **State:** hover turns border and number Reflex Blue; checked fills Reflex Blue with a white number; keyboard focus draws a 2px spot outline offset 2px. Chips and solution rows are two views of one radio group; digit keys pick a step too.

### Choice options
- **Style:** full-width rows on Writing White, 1px Strong Hairline, 12 by 16px padding, a native radio tinted spot, a bold label over a small Ink 2 line.
- **State:** checked turns the border Reflex Blue and the fill Spot Tint.

### Inputs / Fields
- **Style:** Writing White, 1px Strong Hairline, square, spot caret. Textareas use Literata 15px (the tutor is writing prose, at least 104px tall, vertical resize); the name field uses Schibsted Grotesk 17px.
- **Hover:** border to Ink 3.
- **Focus:** border to Reflex Blue plus a 1px spot ring (no outline glow).
- **Error:** a form-level alert above the fields (see Do's and Don'ts on its colour).

### Navigation
- **Top bar:** a solid Reflex Blue field, 60px tall. Brand mark (a square with a bracket and two lines, in white) and "tutor-coach" in 800 17px. Nav links are Blue on Blue, 500 weight; hover goes white; the current section is white with a 3px white bottom border. The tutor's name sits at the right in Blue on Blue with the name in bold white, and hides under 680px.
- **Station strip:** one tick per drill under the bar; answered ticks are spot and link to their feedback, the current drill is a taller Ink tick, future ticks are Strong Hairline. Beside it "Drill 7 of 20 · 6 answered" in small tabular text. Under 680px only the text remains.
- **Pager and back links:** plain spot links with small arrow icons; a 1px Strong Hairline rule above the pager.

### The worked solution and the margin bracket (signature)
The defining component. Each step is a row of gutter number, serif step text and margin.
- **Picking:** the whole row is a label for its chip; hover washes it with 5% spot. On pick the row fills Spot Tint, a 3px square-capped spot bracket (an SVG `[` spanning the row) draws itself in the margin over 320ms (skipped under reduced motion), and the margin reads "YOUR PICK" in spot.
- **Feedback:** the teachers' step gets a solid Ink bracket, "TEACHERS' STEP", "2 of 2 teachers", and a tally of Ink squares (filled per agreeing teacher). If the tutor picked that step, the row takes Green Wash, the bracket turns Verdict Green and the label "YOUR PICK" (or "TUTOR'S PICK" for the expert) sits above it in green. A wrong pick gets Red Wash, a dashed Verdict Red bracket and a red label, so right and wrong differ by stroke style as well as colour. Other steps that drew teacher votes show their count and tally.

### Verdict badges
- **Style:** inline label type (700 12px, uppercase, 0.05em) with a 14px stroke icon, a 1.5px border in the text colour, square.
- **Right:** Verdict Green on Green Wash with a check. **Wrong:** Verdict Red on Red Wash with a cross. **Not graded / not scored yet:** Ink 3, transparent, dashed border, a dashed-dash icon.
- **Placement:** at the right end of each feedback block's head, level with its heading, so the verdict sits beside the evidence that produced it.

### Profile headline and weakness scale
- **Headline:** opened by a 2px Ink rule; the top weakness in Headline-weakness type on the left, four Figure facts on the right, and a Second Paper frame beneath carrying the short-run caveat and the "starting point, not a verdict" framing.
- **Scale:** every weakness rate sits on one fixed 0 to 100% track (14px tall, Second Paper with a 1px Hairline). Reported weaknesses fill spot, unreported fill Ink 3, and a 2px Ink tick that overshoots the track by 4px marks the overall error rate. Axis labels 0%, value, 100% in 11px Ink 3.
- **Status tags:** "Reported" in spot with a 1px spot border; "Below rule" quiet in Ink 3 with a Strong Hairline border.

### Drill cells (evidence grid)
- **Style:** a dense grid of square cells on Writing White with a 1px Strong Hairline: the drill position in 800 22px spot, an optional mono id, then two 14px marks (step, explanation) using check, cross or dash in verdict or Ink 3 colour. A legend below explains the two marks.
- **State:** hover turns the border spot and fills Spot Tint; cells where the top weakness showed are outlined with a doubled spot border; unanswered cells are dashed, transparent and Ink 3.

### Documents in the margin column
- **Teachers' notes:** each note a Literata 15px line in a Writing White box with a 1px Hairline, quoted verbatim.
- **Reference solution (answerbox):** Writing White, 1px Ink border, a Literata numbered list (max 72ch) and a bold answer line.
- **Rationale (expert only):** Spot Tint with a 1px spot border; a small Deep Reflex meta line naming model and prompt version, then Literata 15px text.
- **Slot:** a dashed Strong Hairline box in small Ink 2 for something that will exist later (reply scoring).

## Do's and Don'ts

### Do:
- **Do** keep Reflex Blue the only non-verdict colour; give it a job (number, link, selection, focus, reported) every time it appears.
- **Do** open each section with a 2px Ink rule and divide rows with 1px hairlines.
- **Do** set problems, solutions, explanations, notes and quoted answers in Literata, and interface, labels and numbers in Schibsted Grotesk.
- **Do** hang numbered content off the 72px gutter with 34px spot step numbers, and put judgement in the 168px margin.
- **Do** pair every verdict colour with a shape: a check, cross or dash icon; a solid or dashed bracket; a filled or outlined mark.
- **Do** put a verdict next to the evidence it judges, and say "not graded" (dashed, Ink 3) with the reason when a verdict is absent.
- **Do** plot every weakness rate on the same 0 to 100% scale with the overall-rate tick.
- **Do** keep corners square (0px) on every surface, chip, field and badge.

### Don't:
- **Don't** use Verdict Red or Verdict Green for anything that is not a verdict on the tutor's answer.
- **Don't** add drop shadows, blurs or offset shadows; depth is paper, rule and wash.
- **Don't** round corners or add a third rule weight.
- **Don't** wrap the solution in a card with a radio list; the steps are rows on the page with the margin beside them.
- **Don't** set interface chrome in the serif or quoted content in the sans.
- **Don't** rescale a weakness bar to its own maximum; the scale is fixed.
