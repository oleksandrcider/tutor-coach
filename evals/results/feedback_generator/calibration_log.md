# Feedback judges: calibration log (dev, constructed texts, D-8)

Base texts: template v1 feedbacks + template sentences for reply ratings; injected errors: teacher count, teachers' step, other drill's note, answer, invented claim, flipped explanation verdict. Run: `uv run python -m evals.feedback_judges_calibration`.

| Date | Judge | Version · setting | n | Result | What changed, why |
|---|---|---|---|---|---|
| 2026-12-06 | faithfulness | v1 · low | 60 | clean flagged 63.3%, injected flagged 100% | first run |
| 2026-12-06 | faithfulness | v1 · low | 60 | clean flagged 61.7% (claims supported 91.6% of 730) | calibration text fixed: "No problem was found in your reply" was itself unsupported when a rating was "To some extent"; now "None of the four ratings of your reply is No" |
| 2026-12-06 | faithfulness | v1 · high | 60 | clean flagged 1.7%, injected 100% | effort low → high: the misses were true claims marked unsupported |
| 2026-12-06 | faithfulness | v1 · high | 120 | clean flagged 3.3% (CI 0.8–6.7), injected 120 of 120 | larger sample; accepted |
| 2026-12-06 | reader | v1 · low | 60 | 95.0% recovered, then 93.3% after the text fix | first runs; output fields were free strings |
| 2026-12-06 | reader | v1 · low / medium / high | 60 | 90.0% / 93.3% / 96.7% | output constrained to enum labels (at high effort the free-string field had been filled with a rationale twice) |
| 2026-12-06 | reader | v1 · high | 120 | 95.8% (115) | larger sample; misses: reply dimensions marked failed when the step was wrong or no reply existed (6 fields), explanation re-graded (2) |
| 2026-12-06 | reader | v2 · high | 120 | 98.3% (118) | + rule: reply dimensions are about the reply only |
| 2026-12-06 | reader | v3 · high | 120 | 100% (120) | + rule: report what the text says, don't re-grade; accepted |

Result files: `2026-12-06_dev_calibration_*.json` in this folder. Some early n = 60 files were overwritten by later runs with the same settings.
