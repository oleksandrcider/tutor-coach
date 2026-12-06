"""SQLite storage for the web app: tutors, assessments, answers and per-drill results.

One local file (default `var/tutor_coach.sqlite3`, git-ignored; `TUTOR_COACH_DB` overrides it). Pipeline outputs
are stored as their pydantic JSON so the expert view can show exactly what the graders returned, including the
explanation grader's rationale. `results.reply_score` holds the reply scorer's output (S2); empty when the reply
wasn't scored (rows stored before S2).
"""

from __future__ import annotations

import json
import os
import sqlite3
import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
DEFAULT_DB = ROOT / "var" / "tutor_coach.sqlite3"

SCHEMA = """
CREATE TABLE IF NOT EXISTS tutors (
    id          TEXT PRIMARY KEY,
    name        TEXT NOT NULL,
    created_at  REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS assessments (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    tutor_id     TEXT NOT NULL REFERENCES tutors(id),
    pool         TEXT NOT NULL,                 -- split the drills come from (always dev in S1)
    drill_ids    TEXT NOT NULL,                 -- JSON list, in the order shown
    selection    TEXT NOT NULL,                 -- JSON drill_selector output
    status       TEXT NOT NULL CHECK (status IN ('in_progress', 'finished')),
    profile      TEXT,                          -- JSON profile_aggregator output, once finished
    created_at   REAL NOT NULL,
    finished_at  REAL
);
CREATE TABLE IF NOT EXISTS answers (
    assessment_id  INTEGER NOT NULL REFERENCES assessments(id),
    drill_id       TEXT NOT NULL,
    position       INTEGER NOT NULL,            -- 0-based place in the assessment
    step           INTEGER NOT NULL,            -- 0-based step index, as in the pipeline
    explanation    TEXT NOT NULL,
    reply          TEXT NOT NULL,
    submitted_at   REAL NOT NULL,
    PRIMARY KEY (assessment_id, drill_id)
);
CREATE TABLE IF NOT EXISTS results (
    assessment_id        INTEGER NOT NULL REFERENCES assessments(id),
    drill_id             TEXT NOT NULL,
    step_verdict         TEXT NOT NULL,
    explanation_verdict  TEXT,                  -- NULL when not graded
    not_graded           TEXT,                  -- why the explanation was not graded
    result               TEXT NOT NULL,         -- JSON pipeline.DrillResult
    reply_score          TEXT,                  -- JSON, slice S2
    created_at           REAL NOT NULL,
    PRIMARY KEY (assessment_id, drill_id)
);
"""


def db_path() -> Path:
    return Path(os.getenv("TUTOR_COACH_DB") or DEFAULT_DB)


class Store:
    def __init__(self, path: Path | str | None = None):
        self.path = Path(path) if path else db_path()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as c:
            c.executescript(SCHEMA)

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self.path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        try:
            with conn:
                yield conn
        finally:
            conn.close()

    # tutors
    def upsert_tutor(self, tutor_id: str, name: str) -> None:
        with self.connect() as c:
            c.execute("INSERT INTO tutors (id, name, created_at) VALUES (?, ?, ?) "
                      "ON CONFLICT(id) DO UPDATE SET name = excluded.name", (tutor_id, name, time.time()))

    def tutor(self, tutor_id: str) -> dict | None:
        with self.connect() as c:
            row = c.execute("SELECT * FROM tutors WHERE id = ?", (tutor_id,)).fetchone()
        return dict(row) if row else None

    def tutors(self) -> list[dict]:
        with self.connect() as c:
            return [dict(r) for r in c.execute("SELECT * FROM tutors ORDER BY created_at")]

    # assessments
    def create_assessment(self, tutor_id: str, pool: str, drill_ids: list[str], selection: dict) -> int:
        with self.connect() as c:
            cur = c.execute("INSERT INTO assessments (tutor_id, pool, drill_ids, selection, status, created_at) "
                            "VALUES (?, ?, ?, ?, 'in_progress', ?)",
                            (tutor_id, pool, json.dumps(drill_ids), json.dumps(selection), time.time()))
            return int(cur.lastrowid)

    def assessment(self, assessment_id: int) -> dict | None:
        with self.connect() as c:
            row = c.execute("SELECT * FROM assessments WHERE id = ?", (assessment_id,)).fetchone()
        return _assessment(row) if row else None

    def assessments(self, tutor_id: str) -> list[dict]:
        with self.connect() as c:
            rows = c.execute("SELECT * FROM assessments WHERE tutor_id = ? ORDER BY id", (tutor_id,)).fetchall()
        return [_assessment(r) for r in rows]

    def finish(self, assessment_id: int, profile: dict) -> None:
        with self.connect() as c:
            c.execute("UPDATE assessments SET status = 'finished', profile = ?, finished_at = ? WHERE id = ?",
                      (json.dumps(profile), time.time(), assessment_id))

    # answers + results (written together: a stored answer always has its result)
    def save_drill(self, assessment_id: int, drill_id: str, position: int, step: int, explanation: str,
                   reply: str, result: dict) -> None:
        fb = result["feedback"]
        now = time.time()
        with self.connect() as c:
            c.execute("INSERT INTO answers VALUES (?, ?, ?, ?, ?, ?, ?)",
                      (assessment_id, drill_id, position, step, explanation, reply, now))
            c.execute("INSERT INTO results (assessment_id, drill_id, step_verdict, explanation_verdict, not_graded, "
                      "reply_score, result, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                      (assessment_id, drill_id, fb["step_verdict"], fb["explanation_verdict"],
                       fb["explanation_not_graded"], json.dumps(result["reply"]) if result.get("reply") else None,
                       json.dumps(result), now))

    def drills(self, assessment_id: int) -> dict[str, dict]:
        """drill_id -> {answer fields..., result} for every answered drill of the assessment."""
        with self.connect() as c:
            rows = c.execute("SELECT a.*, r.result, r.reply_score FROM answers a JOIN results r "
                             "USING (assessment_id, drill_id) WHERE assessment_id = ? ORDER BY a.position",
                             (assessment_id,)).fetchall()
        out = {}
        for r in rows:
            d = dict(r)
            d["result"] = json.loads(d["result"])
            d["reply_score"] = json.loads(d["reply_score"]) if d["reply_score"] else None
            out[d["drill_id"]] = d
        return out


def _assessment(row: sqlite3.Row) -> dict:
    d = dict(row)
    d["drill_ids"] = json.loads(d["drill_ids"])
    d["selection"] = json.loads(d["selection"])
    d["profile"] = json.loads(d["profile"]) if d["profile"] else None
    return d
