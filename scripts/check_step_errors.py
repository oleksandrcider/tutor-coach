"""Deterministic checks on StepVerify's marked steps: no LLM.

- wrong arithmetic: the step contains a computation "a op b ... = c" whose left side doesn't evaluate to c.
- went past the answer: the reference final answer appears in a student step before the last one, and the
  student's final answer differs from it.

Tells how much of the error-category space can be decided by code before any codebook/LLM work.

    uv run python scripts/check_step_errors.py
"""

from __future__ import annotations

import json
import math
import re
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw" / "stepverify" / "stepverify.json"
NUM = r"\d+(?:,\d{3})*(?:\.\d+)?"
# left side: numbers joined by operators (allow $, %, spaces, parentheses); right side: one number
# Left side must start a fresh expression: not preceded by a letter/digit, ")", "/", "." or an operator — so
# algebra like "x/2 + 6 = 20" or "2(9)+3" is skipped. Right side must be a complete number: not followed by
# more digits, "/" or "*" (fractions "= 51/60", "= 6/t") or "+/- variable" ("= 35+x").
EQ = re.compile(rf"(?<![\w\)\/\.\+\-\*×−])((?:[\(\s\$]*{NUM}%?[\)\s]*(?:[x×\*\/÷\+\-−]\s*))+"
                rf"[\(\s\$]*{NUM}%?[\)\s]*)=\s*\$?\s*(-?{NUM})(%?)(?![\d,])(?![\.]\d)(?!\s*[\/\*])"
                rf"(?!\s*[\+\-x×\*÷]\s*[\$\dA-Za-z\(])(?!x\b)(?![a-wyz])")   # chains / "0.7x" skipped


def to_float(s: str) -> float:
    return float(s.replace(",", ""))


def equations(text: str) -> list[dict]:
    out = []
    for m in EQ.finditer(text):
        left, right = m.group(1), m.group(2)
        before = text[:m.start()].rstrip()
        if re.search(r"[\+\-\*\/×÷−]$|(?:^|\s)[A-Za-z]\s+[x×]$", before):
            continue                                  # continues an algebraic expression ("x + $500 + ...", "b x 1.5")
        expr = left.replace("$", "").replace("×", "*").replace("÷", "/").replace("−", "-")
        expr = re.sub(r"(?<=\d)\s*x\s*(?=[\d\(\$])", "*", expr)
        expr = re.sub(rf"({NUM})%", r"(\1/100)", expr).replace(",", "")
        if not re.fullmatch(r"[\d\.\s\+\-\*\/\(\)]+", expr):
            continue
        try:
            value = eval(expr, {"__builtins__": {}}, {})  # input checked above: digits/operators only
        except (SyntaxError, ZeroDivisionError):
            continue
        target = to_float(right)
        if m.group(3) == "%" and "%" in left:
            value *= 100                              # "100% - 20% = 80%": compare in percent
        ok = abs(value - target) <= max(0.011, 0.005 * abs(target))   # allow rounding to cents / 0.5%
        ok = ok or (value != int(value) and target in (math.floor(value), math.ceil(value)))  # whole sets / round
        out.append({"text": m.group(0).strip(), "value": round(value, 4), "stated": target, "ok": ok})
    return out


def final_number(text: str) -> float | None:
    nums = re.findall(NUM, text.strip().splitlines()[-1]) if text.strip() else []
    return to_float(nums[-1]) if nums else None


def went_past(r: dict) -> int | None:
    """Index of the first step (before the final-answer step) that states the reference answer, if the
    student's final answer differs from it."""
    ref = final_number(r["reference_solution"])
    steps = r["student_incorrect_solution"]
    student_final = final_number(steps[-1])
    if ref is None or student_final is None or abs(student_final - ref) < 1e-9:
        return None
    for i, s in enumerate(steps[:-2]):            # last two: concluding statement + bare answer
        if any(abs(to_float(n) - ref) < 1e-9 for n in re.findall(rf"=\s*\$?\s*({NUM})", s)):
            return i
    return None


def main() -> None:
    rows = json.loads(RAW.read_text(encoding="utf-8"))
    by_sol: dict[str, list[dict]] = defaultdict(list)
    for r in rows:
        by_sol[" ".join(r["student_incorrect_solution"]).lower()].append(r)
    sols = list(by_sol.values())

    res = []
    for g in sols:
        r = g[0]
        steps = r["student_incorrect_solution"]
        eqs = [equations(s) for s in steps]
        first_false = next((i for i, e in enumerate(eqs) if any(not q["ok"] for q in e)), None)
        idx = [x["incorrect_index"] for x in g]
        res.append({
            "n_teachers": len(g), "teacher_steps": idx, "teacher_categories": [x["error_category"] for x in g],
            "n_equations": sum(len(e) for e in eqs),
            "first_false_equation_step": first_false,
            "false_equations": [q for e in eqs for q in e if not q["ok"]],
            "went_past_step": went_past(r),
            "majority_step": Counter(idx).most_common(1)[0][0] if Counter(idx).most_common(1)[0][1] > len(g) / 2
            else None,
        })

    n = len(res)
    arith = [x for x in res if x["first_false_equation_step"] is not None]
    arith_at_teacher = [x for x in arith if x["first_false_equation_step"] in x["teacher_steps"]]
    past = [x for x in res if x["went_past_step"] is not None]
    calc_label = [x for x in res if "Calculation error easily solved by a calculator" in x["teacher_categories"]]
    past_label = [x for x in res if "Reached correct solution but proceeded further" in x["teacher_categories"]]
    summary = {
        "solutions": n,
        "solutions_with_any_equation": sum(x["n_equations"] > 0 for x in res),
        "wrong_arithmetic_anywhere": len(arith),
        "wrong_arithmetic_at_a_teacher_marked_step": len(arith_at_teacher),
        "went_past_detected": len(past),
        "decided_by_code (either check)": len({id(x) for x in arith_at_teacher} | {id(x) for x in past}),
        "teacher_label_calc_on_solution": len(calc_label),
        "  ...of which code finds wrong arithmetic": sum(x["first_false_equation_step"] is not None
                                                         for x in calc_label),
        "teacher_label_went_past_on_solution": len(past_label),
        "  ...of which code detects went past": sum(x["went_past_step"] is not None for x in past_label),
        "code went past, but no teacher said so": sum("Reached correct solution but proceeded further"
                                                      not in x["teacher_categories"] for x in past),
    }
    out = ROOT / "data" / "processed" / "stepverify_code_checks.jsonl"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in res), encoding="utf-8")
    print(json.dumps(summary, indent=1))
    print("saved", out.relative_to(ROOT))


if __name__ == "__main__":
    main()
