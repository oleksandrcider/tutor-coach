# explanation_grader calibration log

Reference: StepVerify teachers' descriptions (D-8), dev split, `data/processed/explanation_refs_dev.jsonl`: 109 held-out (should be *same*), 66 other-drill (should be *different*). Metrics: false penalty and detection with 95% bootstrap CIs (no κ: the reference is constructed, not per-item human labels; judge-calibration skill). "Reading" columns use the cause tags from `docs/05_evaluation/03_error_analysis.md` (developer's reading, not gold).

| Date | Prompt | Model | False penalty (CI) | Detection (CI) | Reading: too strict / too lenient / no-error notes accepted | Cost | What changed, why | Kept? |
|---|---|---|---|---|---|---|---|---|
| 2026-12-05 | v1 | haiku | 0/5 | 5/5 | — | — | task + 3 labels (pilot of 10) | replaced: "partly" can't be checked against the reference |
| 2026-12-05 | v2 | haiku | 28.4% (20.2–36.7) | 90.9% (83.3–97.0) | 5 / 3 / 6 | $0.03 | binary labels | replaced by v4 |
| 2026-12-05 | v3 | haiku | 34.9% (26.6–44.0) | 98.5% (95.5–100) | 5 / 1 / 0 | $0.03 | + label definitions, to fix strict and lenient errors | no: "too vague" clause rejected short specific texts |
| 2026-12-05 | v4 | haiku | 30.3% (22.0–38.5) | 97.0% (92.4–100) | 5 / 1 / 0 | $0.03 | vagueness clause narrowed (short text is *same* if, read with the step, it can only mean the teachers' error) | **yes, current** |
| 2026-12-05 | v5 | haiku | 24.8% (17.4–33.0) | 93.9% (87.9–98.5) | 3 / 3 / 4 | $0.04 | + 3 anchor examples from the few-shot split (clear same, borderline same, clear different) | no: lower false penalty comes from accepting notes that name no error; more lenient on other drills |
| 2026-12-05 | v4 | sonnet | 27.5% (19.3–35.8) | 98.5% (95.5–100) | 3 / 0 / 2 | $0.51 | model comparison (project plan 4.1) | no: within Haiku's CIs at 18× the cost |
| 2026-12-05 | v4 | opus | 28.4% (20.2–37.6) | 98.5% (95.5–100) | 4 / 0 / 0 | $0.94 | model comparison | no: within Haiku's CIs at 33× the cost |

Model agreement on the 175 items: Haiku–Sonnet 165, Haiku–Opus 166, Sonnet–Opus 170. All three models sit near 28–30% false penalty, which supports the error analysis: the gap to ≤ 10% is in the reference, not in model capability.

Bias checks (v4, Haiku, 10 items, `2026-12-05_dev_bias_v4_claude-haiku-5-5.json`): order 1 flip, length 1, tone 1 — all on the same item (`x_5030b6166ba0_heldout0`, "1 glass of water was added", a borderline note that v3 judged *different*). No flip on the other 9; the changes move a borderline verdict, they don't push in one direction.

2026-12-06, after the blind review (D-14). Raw / reviewed false penalty, raw / reviewed detection, Haiku:

| Version | Effort | FP raw | FP reviewed | Det raw | Det reviewed | Cost (175) | Kept? |
|---|---|---|---|---|---|---|---|
| v4 | low | 30.3% | 12.1% | 97.0% | 96.4% | $0.03 | replaced |
| v6 | low | 30.3% | 10.6% | 95.5% | 94.6% | $0.03 | no |
| v4 | high | 25.7% | 9.1% | 93.9% | 92.9% | $0.05 | no |
| v6 | medium | 25.7% | 9.1% | 97.0% | 96.4% | $0.04 | no |
| v6 | high | 21.1% | 4.5% | 95.5% | 94.6% | $0.05 | **yes** |

Bias checks, v6 · high: order 0, length 0, tone 0 flips.
