# Architecture (generated from `src/tutor_coach/registry.yaml` by `sync-docs`)

Slice S1 (diagnosis). Last synced 2026-11-29. Registry and code checked: 4 component files, 4 registry entries; prompt `reasoning_parser/v3` (selected after iteration, see eval summary) and model `claude-sonnet-5-5` match what `run` uses.

## Data flow

```mermaid
flowchart LR
    data[("Prepared drills<br/>bridge_dev / test")]
    alts[("alternatives.jsonl<br/>expert-accepted error types")]
    sel["drill_selector<br/>stratified, seeded"]
    tutor(["Tutor<br/>drill form: mistake / why / next / reply"])
    parser{{"reasoning_parser<br/>LLM: claude-sonnet-5-5"}}
    grader["error_grader<br/>membership rule"]
    agg["profile_aggregator<br/>k = 3 rule"]
    expert(["Expert<br/>profile with evidence"])
    traces[(".cache/traces<br/>one line per call")]

    data -->|"pool of DrillItem"| sel
    sel -->|"20 conv_ids"| tutor
    tutor -->|"answers: mistake, why"| parser
    parser -->|"parsed error type + rationale"| grader
    alts -->|"accepted error types"| grader
    grader -->|"verdict per drill"| agg
    agg -->|"top weakness, ranked list, evidence"| expert
    parser -.->|"model, prompt version, tokens"| traces

    classDef llm fill:#e8f0fe,stroke:#3b6ea8;
    class parser llm;
```

The hexagon is the only LLM call; everything else is deterministic code (AGENTS.md: deterministic code over LLM where possible).

## Components

| Component | Purpose | Input | Output | Model call | Tool calls | Eval | Latest score (dev) |
|---|---|---|---|---|---|---|---|
| drill_selector | Pick ~20 drills, 5 per graded error type | pool of drill items, n, seed | conv_ids + per-type counts | none (counting) | — | `evals/drill_selector.py` | coverage 1.00 (random: 0.106) |
| reasoning_parser | Map the tutor's "why" answer to the error type the tutor believes | conversation, lesson topic, "mistake" + "why" answers | guess / misinterpret / careless / right-idea / unclear + rationale | `claude-sonnet-5-5`, prompt `reasoning_parser/v3`, effort low, cached | — | `evals/reasoning_parser.py` | macro-F1 0.969 on simulated text (keyword 0.677; minimal prompt 0.897) |
| error_grader | Is the diagnosis accepted by any expert? | parsed type + accepted types | correct / wrong / unclear + rationale | none (membership) | — | `evals/profile_aggregator.py` | false-penalty 0.013 |
| profile_aggregator | Rank diagnosis weaknesses with the tutor's own answers as evidence | graded drills | top weakness (misdiagnoses:X / none), ranked list | none (counting, k = 3) | — | `evals/profile_aggregator.py` | top-1 0.867 vs planned (ceiling 0.867), 1.00 vs realized |

| feedback_generator | Explain the verdict to the tutor and show the expert's reply | conversation, tutor's answers, parsed type, verdict, expert annotations | headline (copied) + explanation + expert reply (copied) | `claude-haiku-5-5`, prompt `feedback_generator/v1`; baseline `template/v1` | — | `evals/feedback_generator.py` (judge `claude-opus-5-5`, uncalibrated) | faithful 0.534 (template 1.00), helpful-yes 0.517 (template 0.00) — iterating |

Not yet built: strategy grading (S2), reply scorer (S3), UI. The diagram and walkthrough don't include feedback_generator yet; they'll be updated once its prompt version is selected.

## Walkthrough: one drill, from a real trace

Persona **P04** (planned weakness: misdiagnoses careless), drill `c_3c22a41c757e`. Outputs below are copied from `data/simulated/answers/s1_dev_v3.jsonl`, `evals/results/reasoning_parser/2026-11-29_dev_v3_claude-sonnet-5-5_all.json` and `.cache/traces/2026-11-29.jsonl`.

1. **drill_selector** puts the drill in P04's set of 20. Lesson `5.4H.Volume of Composite Rectangular Prisms`:
   > Tutor: Great! Plus 1 Point. · Tutor: V = 2 x 2 x 13. · Tutor: What is 2 x 2 x 13? · **Student: 49**

   Experts' accepted error type: **careless** (`alternatives.jsonl`).
2. **Tutor (simulated)** fills in the form. Injected: P04 was made to believe *misinterpret*.
   - mistake: "The student answered 49 when 2 x 2 x 13 is 52, so their number is off even though the setup was right."
   - why: "I think the student can multiply these numbers, but they seemed to read the problem as asking for something other than the product, maybe adding the numbers or working out a different part of the shape, which is how they landed on 49 instead of 52."
3. **reasoning_parser** (`claude-sonnet-5-5`, `reasoning_parser/v3`; trace: 869 input / 73 output tokens, 2.3 s, not cached on first call):
   - error_type: **misinterpret**
   - rationale: "The tutor says the student can multiply but read the problem as asking for something other than the product (e.g., adding or computing a different part), which is a misreading of what was asked."

   It reports the tutor's belief, not the true cause — as required.
4. **error_grader** (trace: `verdict: wrong`): misinterpret is not among the expert diagnoses (careless).
5. **profile_aggregator** (trace: `top_weakness: misdiagnoses:careless`, 20 drills): this drill is one of P04's 4 wrong answers on careless drills (4 of 5, rate 80%) → top weakness **misdiagnoses:careless**, with this "why" answer listed as evidence; next is misinterpret (1 of 5).
