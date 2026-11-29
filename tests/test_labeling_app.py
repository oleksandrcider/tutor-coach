"""Labelling app (src/tutor_coach/labeling_app.py): save keeps everything else, done-detection, blind rating.

Only temporary copies of the human files are written; the real files are never modified.
"""

from __future__ import annotations

import builtins
import hashlib
import io
import os
import shutil
from pathlib import Path

import pytest

from tutor_coach import labeling_app as app

REAL = {"s1": app.S1_FILE, "feedback": app.FEEDBACK_FILE}
SRC = Path(app.__file__).read_text(encoding="utf-8")


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


@pytest.fixture(scope="module", autouse=True)
def real_files_untouched():
    before = {k: sha(p) for k, p in REAL.items()}
    yield
    assert {k: sha(p) for k, p in REAL.items()} == before


@pytest.fixture
def s1_copy(tmp_path) -> Path:
    return Path(shutil.copy(app.S1_FILE, tmp_path / app.S1_FILE.name))


@pytest.fixture
def fb_copy(tmp_path) -> Path:
    return Path(shutil.copy(app.FEEDBACK_FILE, tmp_path / app.FEEDBACK_FILE.name))


def test_unchanged_rewrite_is_byte_identical(s1_copy, fb_copy):
    for path in (s1_copy, fb_copy):
        before = path.read_bytes()
        app.save_rows(path, app.load_rows(path))
        assert path.read_bytes() == before
        assert not [p for p in path.parent.iterdir() if p.name.endswith(".tmp")]


def test_s1_round_trip_keeps_fields_and_order(s1_copy):
    rows = app.load_rows(s1_copy)
    target = rows[3]
    answers = {qid: f"answer to {qid} é" for qid in app.QUESTION_IDS}
    app.save_item(s1_copy, "conv_id", app.apply_s1(target, answers, app.INTENDED_OPTIONS[0]))

    after = app.load_rows(s1_copy)
    assert [r["conv_id"] for r in after] == [r["conv_id"] for r in rows]
    for i, (a, b) in enumerate(zip(rows, after, strict=True)):
        if i != 3:
            assert a == b
    saved = after[3]
    assert set(saved) == set(target)
    changed = ("answers", "intended_error_type", "context_sufficient")
    assert {k: saved[k] for k in saved if k not in changed} == {k: target[k] for k in target if k not in changed}
    assert saved.get("context_sufficient") in (None, True)
    assert [(a["id"], a["question"]) for a in saved["answers"]] == \
        [(a["id"], a["question"]) for a in target["answers"]]
    assert [a["answer"] for a in saved["answers"]] == [answers[q] for q in app.QUESTION_IDS]
    assert saved["intended_error_type"] == app.INTENDED_OPTIONS[0]
    assert app.s1_done(saved)
    # same JSON style as the generator: sorted keys, non-ASCII kept, one object per line
    assert "é" in s1_copy.read_text(encoding="utf-8")
    assert s1_copy.read_text(encoding="utf-8") == app.dump_rows(after)


def test_feedback_round_trip_keeps_types_and_order(fb_copy):
    rows = app.load_rows(fb_copy)
    target = rows[-1]
    app.save_item(fb_copy, "rating_id", app.apply_feedback(target, True, False, "partly", " one line "))

    after = app.load_rows(fb_copy)
    assert [r["rating_id"] for r in after] == [r["rating_id"] for r in rows]
    assert after[:-1] == rows[:-1]
    saved = after[-1]
    assert {k: v for k, v in saved.items() if k not in ("ratings", "note")} == \
        {k: v for k, v in target.items() if k not in ("ratings", "note")}
    assert saved["ratings"] == {"verdict_consistent": True, "faithful": False, "helpful": "partly"}
    assert saved["note"] == "one line"
    line = fb_copy.read_text(encoding="utf-8").splitlines()[-1]
    assert '"faithful": false' in line and '"verdict_consistent": true' in line and '"helpful": "partly"' in line


def test_partial_save_resumes_but_is_not_done(s1_copy, fb_copy):
    row = app.load_rows(s1_copy)[0]
    app.save_item(s1_copy, "conv_id", app.apply_s1(row, {"mistake": "partial"}, ""))
    resumed = app.find_row(s1_copy, "conv_id", row["conv_id"])
    assert resumed["answers"][0]["answer"] == "partial"
    assert not app.s1_done(resumed)

    fb = app.load_rows(fb_copy)[0]
    app.save_item(fb_copy, "rating_id", app.apply_feedback(fb, False, None, None, ""))
    resumed = app.find_row(fb_copy, "rating_id", fb["rating_id"])
    assert resumed["ratings"]["verdict_consistent"] is False
    assert app.feedback_missing(resumed) == ["faithful", "helpful"]


def test_s1_done_detection():
    row = app.load_rows(app.S1_FILE)[0]
    full = app.apply_s1(row, dict.fromkeys(app.QUESTION_IDS, "x"), "unsure")
    assert app.s1_done(full)
    assert not app.s1_done(app.apply_s1(row, dict.fromkeys(app.QUESTION_IDS, "x"), ""))
    for qid in app.QUESTION_IDS:
        answers = dict.fromkeys(app.QUESTION_IDS, "x") | {qid: "   "}
        assert app.s1_missing(app.apply_s1(row, answers, "unsure")) == [qid]
    assert not app.s1_done({**full, "intended_error_type": "not-a-label"})


def test_s1_not_enough_context_flag_marks_done_without_answers(s1_copy):
    row = app.load_rows(s1_copy)[0]
    flagged = app.apply_s1(row, {}, "", insufficient=True)
    assert flagged["context_sufficient"] is False and app.s1_done(flagged) and app.s1_missing(flagged)
    app.save_item(s1_copy, "conv_id", flagged)
    assert app.load_rows(s1_copy)[0]["context_sufficient"] is False
    unflagged = app.apply_s1(flagged, dict.fromkeys(app.QUESTION_IDS, "x"), "unsure")
    assert unflagged["context_sufficient"] is True and app.s1_done(unflagged)


def test_feedback_done_detection():
    row = app.load_rows(app.FEEDBACK_FILE)[0]
    assert app.feedback_done(app.apply_feedback(row, False, False, "no", ""))
    assert not app.feedback_done(app.apply_feedback(row, True, True, None, "note"))
    assert not app.feedback_done(app.apply_feedback(row, True, None, "yes", ""))
    assert not app.feedback_done({**row, "ratings": {"verdict_consistent": 1, "faithful": True, "helpful": "yes"}})


def test_progress_and_next_unlabelled():
    rows = [{"d": True}, {"d": False}, {"d": True}, {"d": False}]
    done = lambda r: r["d"]
    assert app.progress(rows, done) == (2, 4)
    assert app.next_unlabelled(rows, done) == 1
    assert app.next_unlabelled(rows, done, 2) == 3
    assert app.next_unlabelled([{"d": False}, {"d": True}, {"d": True}], done, 1) == 0  # wraps around
    assert app.next_unlabelled([{"d": True}], done) is None


def test_label_options_come_from_taxonomy():
    from tutor_coach.taxonomy import GRADED_ERRORS
    assert app.INTENDED_OPTIONS == (*GRADED_ERRORS, "unsure")


def test_readme_sections_are_found():
    text = app.README_FILE.read_text(encoding="utf-8")
    assert "intended_error_type" in app.readme_section(text, app.S1_FILE.name)
    assert "verdict_consistent" in app.readme_section(text, app.FEEDBACK_FILE.name)


def test_feedback_page_never_opens_the_key_file(fb_copy, monkeypatch):
    # static: the app never names the key file nor the expert-label sources
    for forbidden in ("ratings_key", "_key.json", "data/processed", '"processed"', "alternatives"):
        assert forbidden not in SRC
    # dynamic: run the feedback load / save / progress path and record every file opened
    opened: list[str] = []
    real_open, real_io_open = builtins.open, io.open
    real_os_open = os.open

    def spy(file, *a, **k):
        opened.append(str(file))
        return real_open(file, *a, **k)

    def os_spy(file, *a, **k):
        opened.append(str(file))
        return real_os_open(file, *a, **k)

    monkeypatch.setattr(builtins, "open", spy)
    monkeypatch.setattr(io, "open", spy)
    monkeypatch.setattr(os, "open", os_spy)
    rows = app.load_rows(fb_copy)
    app.progress(rows, app.feedback_done)
    app.next_unlabelled(rows, app.feedback_done)
    app.save_item(fb_copy, "rating_id", app.apply_feedback(rows[0], True, True, "yes", ""))
    app.find_row(fb_copy, "rating_id", rows[0]["rating_id"])
    monkeypatch.setattr(builtins, "open", real_open)
    monkeypatch.setattr(io, "open", real_io_open)
    monkeypatch.setattr(os, "open", real_os_open)
    assert opened, "spy recorded nothing"
    assert not [p for p in opened if "key" in Path(p).name]
