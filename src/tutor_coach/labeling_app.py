"""Local labelling app for the human-label files in evals/human/ (guide: evals/human/README.md).

Run: uv run streamlit run src/tutor_coach/labeling_app.py

Two tasks:
- S1 tutor answers (s1_tutor_answers.jsonl): you answer the drill form as a novice tutor, from the
  conversation only. This page reads nothing but that file, the drill form and the README.
- Feedback ratings (feedback_ratings.jsonl): blind rating of feedback texts. This page reads only that
  file and the README; it never reads the key file that says where each feedback came from.

Load / save / progress logic is plain functions (tested in tests/test_labeling_app.py); the Streamlit UI
is in main(). Every save rewrites the whole file atomically, keeping all other fields and the line order.
"""

from __future__ import annotations

import copy
import json
import os
import tempfile
from collections.abc import Callable
from pathlib import Path

import yaml

from tutor_coach.taxonomy import GRADED_ERRORS

ROOT = Path(__file__).resolve().parents[2]
HUMAN_DIR = ROOT / "evals" / "human"
S1_FILE = HUMAN_DIR / "s1_tutor_answers.jsonl"
FEEDBACK_FILE = HUMAN_DIR / "feedback_ratings.jsonl"
README_FILE = HUMAN_DIR / "README.md"
DRILL_FORM = yaml.safe_load((Path(__file__).with_name("drill_form.yaml")).read_text(encoding="utf-8"))

# `unsure` is allowed for the tutor's own intended type (README); the graded labels come from taxonomy.yaml.
INTENDED_OPTIONS: tuple[str, ...] = (*GRADED_ERRORS, "unsure")
RATING_LABELS: tuple[str, ...] = ("verdict_consistent", "faithful", "helpful")
HELPFUL_OPTIONS: tuple[str, ...] = ("yes", "partly", "no")
QUESTION_IDS: tuple[str, ...] = tuple(q["id"] for q in DRILL_FORM["questions"])
QUESTION_HELP: dict[str, str] = {q["id"]: q["help"] for q in DRILL_FORM["questions"]}


# ---------------------------------------------------------------- file I/O

def load_rows(path: Path) -> list[dict]:
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]


def dump_rows(rows: list[dict]) -> str:
    """Same style as evals/common.write_jsonl and scripts/prepare_data.py."""
    return "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in rows)


def save_rows(path: Path, rows: list[dict]) -> None:
    """Atomic rewrite: write a temp file in the same directory, then os.replace it over the original."""
    mode = path.stat().st_mode & 0o777 if path.exists() else 0o644
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(dump_rows(rows))
            f.flush()
            os.fsync(f.fileno())
        os.chmod(tmp, mode)
        os.replace(tmp, path)
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise


def save_item(path: Path, id_field: str, new_row: dict) -> None:
    """Replace the row whose `id_field` matches new_row's, re-reading the file first; other rows untouched."""
    rows = load_rows(path)
    matches = [i for i, r in enumerate(rows) if r.get(id_field) == new_row[id_field]]
    if len(matches) != 1:
        raise ValueError(f"{path.name}: expected one row with {id_field}={new_row[id_field]!r}, found {len(matches)}")
    rows[matches[0]] = new_row
    save_rows(path, rows)


def find_row(path: Path, id_field: str, value: str) -> dict:
    """The current on-disk row for this item (saves build on it, so no field is lost)."""
    return next(r for r in load_rows(path) if r.get(id_field) == value)


# ---------------------------------------------------------------- S1 tutor answers

def s1_missing(row: dict) -> list[str]:
    answers = {a.get("id"): a.get("answer") or "" for a in row.get("answers", [])}
    missing = [qid for qid in QUESTION_IDS if not str(answers.get(qid, "")).strip()]
    if row.get("intended_error_type") not in INTENDED_OPTIONS:
        missing.append("intended_error_type")
    return missing


def s1_done(row: dict) -> bool:
    """Done when every answer is filled, or when the drill is flagged as not diagnosable from its context."""
    return row.get("context_sufficient") is False or not s1_missing(row)


def apply_s1(row: dict, answers: dict[str, str], intended: str | None, insufficient: bool = False) -> dict:
    """New row with the answers / intended type filled in; every other field kept as is.

    `insufficient` records the tutor's "not enough context to tell what the student got wrong" flag
    (context_sufficient = False), which validates the diagnosability screen (data report Q15).
    """
    out = copy.deepcopy(row)
    for a in out["answers"]:
        if a["id"] in answers:
            a["answer"] = (answers[a["id"]] or "").strip()
    out["intended_error_type"] = intended if intended in INTENDED_OPTIONS else ""
    if "context_sufficient" in out or insufficient:
        out["context_sufficient"] = not insufficient
    return out


# ---------------------------------------------------------------- feedback ratings

def feedback_missing(row: dict) -> list[str]:
    r = row.get("ratings") or {}
    missing = [k for k in ("verdict_consistent", "faithful") if not isinstance(r.get(k), bool)]
    if r.get("helpful") not in HELPFUL_OPTIONS:
        missing.append("helpful")
    return missing


def feedback_done(row: dict) -> bool:
    return not feedback_missing(row)


def apply_feedback(row: dict, verdict_consistent: bool | None, faithful: bool | None, helpful: str | None,
                   note: str) -> dict:
    out = copy.deepcopy(row)
    out["ratings"] = {**out.get("ratings", {}),
                      "verdict_consistent": verdict_consistent if isinstance(verdict_consistent, bool) else None,
                      "faithful": faithful if isinstance(faithful, bool) else None,
                      "helpful": helpful if helpful in HELPFUL_OPTIONS else None}
    out["note"] = (note or "").strip()
    return out


# ---------------------------------------------------------------- progress

def progress(rows: list[dict], done: Callable[[dict], bool]) -> tuple[int, int]:
    return sum(done(r) for r in rows), len(rows)


def next_unlabelled(rows: list[dict], done: Callable[[dict], bool], start: int = 0) -> int | None:
    """First not-done index at or after `start`, wrapping around; None when everything is done."""
    n = len(rows)
    for k in range(n):
        i = (start + k) % n
        if not done(rows[i]):
            return i
    return None


def readme_section(text: str, filename: str) -> str:
    """The README's `## ...` section whose heading names `filename` (the labelling guide for that file)."""
    parts = text.split("\n## ")
    for part in parts[1:]:
        heading = part.split("\n", 1)[0]
        if filename in heading:
            return "## " + part.strip()
    return ""


# ---------------------------------------------------------------- UI

TASKS = {
    "s1": {"title": "S1 tutor answers", "path": S1_FILE, "id_field": "conv_id", "done": s1_done,
           "missing": s1_missing},
    "feedback": {"title": "Feedback ratings", "path": FEEDBACK_FILE, "id_field": "rating_id",
                 "done": feedback_done, "missing": feedback_missing},
}


def main() -> None:  # pragma: no cover - exercised by running the app
    import streamlit as st

    st.set_page_config(page_title="tutor-coach labelling", layout="wide")
    ss = st.session_state

    task = st.sidebar.radio("Task", list(TASKS), format_func=lambda t: TASKS[t]["title"], key="task")
    cfg = TASKS[task]
    path: Path = cfg["path"]
    rows = load_rows(path)
    if not rows:
        st.error(f"{path.name} is empty")
        return
    idx_key = f"idx_{task}"
    if idx_key not in ss:
        first = next_unlabelled(rows, cfg["done"])
        ss[idx_key] = first if first is not None else 0
    ss[idx_key] = min(ss[idx_key], len(rows) - 1)

    def go(i: int) -> None:
        ss[idx_key] = i % len(rows)

    def go_next_unlabelled() -> None:
        nxt = next_unlabelled(load_rows(path), cfg["done"], ss[idx_key])
        if nxt is not None:
            ss[idx_key] = nxt

    # sidebar: progress + navigation
    n_done, total = progress(rows, cfg["done"])
    st.sidebar.markdown(f"**Progress: {n_done} / {total} labelled**")
    st.sidebar.progress(n_done / total)
    st.sidebar.button("Next unlabelled", on_click=go_next_unlabelled, width="stretch",
                      disabled=n_done == total)
    c1, c2 = st.sidebar.columns(2)
    c1.button("Prev", on_click=go, args=(ss[idx_key] - 1,), width="stretch")
    c2.button("Next", on_click=go, args=(ss[idx_key] + 1,), width="stretch")
    st.sidebar.selectbox(
        "Jump to item", range(len(rows)), key=idx_key,
        format_func=lambda i: f"{i + 1:>2}. {'[done]' if cfg['done'](rows[i]) else '[ ]'} {rows[i][cfg['id_field']]}")
    st.sidebar.caption(f"File: evals/human/{path.name}. Saving rewrites the file; "
                       "unsaved edits are lost when you move to another item.")

    if flash := ss.pop("flash", None):
        st.success(flash)

    with st.expander("Labelling guide (evals/human/README.md)", expanded=False):
        st.markdown(readme_section(README_FILE.read_text(encoding="utf-8"), path.name))

    i = ss[idx_key]
    row = rows[i]
    missing = cfg["missing"](row)
    status = "done" if not missing else "missing: " + ", ".join(missing)
    st.subheader(f"{cfg['title']} — item {i + 1} of {total} ({status})")

    if task == "s1":
        _s1_page(st, row)
    else:
        _feedback_page(st, row)


def _conversation(st, lesson_topic: str, history: list[dict]) -> None:  # pragma: no cover
    st.markdown(f"**Lesson topic:** {lesson_topic}")
    for turn in history:
        icon = ":material/person:" if turn["speaker"] == "student" else ":material/school:"
        with st.chat_message(turn["speaker"], avatar=icon):
            st.markdown(f"**{turn['speaker']}:** {turn['text']}")


def _after_save(st, task: str, path: Path, done: Callable[[dict], bool], advance: bool, saved: dict) -> None:
    ss = st.session_state
    msg = "Saved" + (" (complete)." if done(saved) else " (incomplete: still has empty fields).")
    if advance:
        nxt = next_unlabelled(load_rows(path), done, ss[f"idx_{task}"])
        if nxt is not None:
            ss[f"idx_{task}"] = nxt
        else:
            msg += " Everything in this file is labelled."
    ss["flash"] = msg


def _s1_page(st, row: dict) -> None:  # pragma: no cover
    ss = st.session_state
    conv = row["conv_id"]
    left, right = st.columns([1, 1])
    with left:
        st.markdown("#### Conversation")
        st.caption("Answer as the tutor, from the conversation only. The last turn is the student's mistake.")
        _conversation(st, row["lesson_topic"], row["history"])

    def save(advance: bool) -> None:
        answers = {a["id"]: ss.get(f"s1_{conv}_{a['id']}", a["answer"]) for a in row["answers"]}
        new = apply_s1(find_row(S1_FILE, "conv_id", conv), answers,
                       ss.get(f"s1_{conv}_intended") or "", insufficient=bool(ss.get(f"s1_{conv}_insufficient")))
        save_item(S1_FILE, "conv_id", new)
        _after_save(st, "s1", S1_FILE, s1_done, advance, new)

    with right, st.form(f"form_s1_{conv}"):
        st.markdown("#### Your answers")
        st.checkbox("Not enough context to tell what the student got wrong (skip this drill)",
                    value=row.get("context_sufficient") is False, key=f"s1_{conv}_insufficient",
                    help="Tick and save to skip. The answers below are then not needed.")
        for a in row["answers"]:
            st.text_area(a["question"], value=a["answer"], help=QUESTION_HELP.get(a["id"]),
                         key=f"s1_{conv}_{a['id']}", height=110)
        opts = ["", *INTENDED_OPTIONS]
        cur = row.get("intended_error_type") or ""
        st.selectbox("intended_error_type — the error type you meant in your 'why' answer", opts,
                     index=opts.index(cur) if cur in opts else 0, key=f"s1_{conv}_intended",
                     format_func=lambda o: o or "(choose)")
        b1, b2 = st.columns(2)
        b1.form_submit_button("Save", on_click=save, args=(False,), width="stretch")
        b2.form_submit_button("Save & next unlabelled", on_click=save, args=(True,), type="primary",
                              width="stretch")


def _feedback_page(st, row: dict) -> None:  # pragma: no cover
    ss = st.session_state
    rid = row["rating_id"]
    inp = row["input"]
    left, right = st.columns([1, 1])
    with left:
        st.markdown("#### Conversation")
        _conversation(st, inp["lesson_topic"], inp["history"])
        st.markdown("#### Tutor's answers")
        st.markdown(f"**What did the student get wrong?**  \n{inp.get('mistake', '')}")
        st.markdown(f"**Why?**  \n{inp.get('why', '')}")
        st.markdown(f"**Parsed error type:** `{inp.get('parsed_error_type')}`  \n"
                    f"**Verdict:** `{inp.get('verdict')}`")
        st.markdown("#### Expert diagnoses")
        for n, e in enumerate(inp.get("experts", []), 1):
            st.markdown(f"**Expert {n}:** error type `{e.get('error_type')}`, strategy `{e.get('strategy')}`, "
                        f"intention `{e.get('intention')}`  \n> {e.get('expert_reply', '')}")

    def save(advance: bool) -> None:
        new = apply_feedback(find_row(FEEDBACK_FILE, "rating_id", rid),
                             ss.get(f"fb_{rid}_verdict_consistent"), ss.get(f"fb_{rid}_faithful"),
                             ss.get(f"fb_{rid}_helpful"), ss.get(f"fb_{rid}_note", ""))
        save_item(FEEDBACK_FILE, "rating_id", new)
        _after_save(st, "feedback", FEEDBACK_FILE, feedback_done, advance, new)

    with right:
        st.markdown("#### Feedback the tutor sees")
        with st.container(border=True):
            st.markdown(f"**{row['headline']}**")
            st.markdown(row["feedback"])
        r = row.get("ratings") or {}
        with st.form(f"form_fb_{rid}"):
            st.markdown("#### Your ratings")
            yes_no = [True, False]
            for label, question in (
                    ("verdict_consistent", "verdict_consistent — consistent with the verdict?"),
                    ("faithful", "faithful — every claim supported by the conversation, answers, experts?")):
                st.radio(question, yes_no, index=yes_no.index(r[label]) if isinstance(r.get(label), bool) else None,
                         format_func=lambda v: "true" if v else "false", horizontal=True, key=f"fb_{rid}_{label}")
            hv = r.get("helpful")
            st.radio("helpful", list(HELPFUL_OPTIONS),
                     index=HELPFUL_OPTIONS.index(hv) if hv in HELPFUL_OPTIONS else None,
                     horizontal=True, key=f"fb_{rid}_helpful")
            st.text_input("note (optional, one line on why)", value=row.get("note", ""), key=f"fb_{rid}_note")
            b1, b2 = st.columns(2)
            b1.form_submit_button("Save", on_click=save, args=(False,), width="stretch")
            b2.form_submit_button("Save & next unlabelled", on_click=save, args=(True,), type="primary",
                                  width="stretch")


if __name__ == "__main__":
    main()
