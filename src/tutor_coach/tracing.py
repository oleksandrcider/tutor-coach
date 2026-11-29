"""Minimal tracing: one JSON line per component call in .cache/traces/<date>.jsonl.

Records component, input id, prompt version, model, latency and token counts (add-component skill).
Langfuse export is added once a Langfuse project is configured (04_project_plan.md).
"""

from __future__ import annotations

import json
import threading
import time
from contextlib import contextmanager
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TRACE_DIR = ROOT / ".cache" / "traces"
_lock = threading.Lock()


@contextmanager
def span(component: str, input_id: str, **attrs):
    record = {"component": component, "input_id": input_id, **attrs}
    start = time.perf_counter()
    try:
        yield record          # callers add model, prompt_version, tokens, output summary
        record["status"] = "ok"
    except Exception as e:
        record["status"] = "error"
        record["error"] = repr(e)
        raise
    finally:
        record["latency_ms"] = round(1000 * (time.perf_counter() - start), 1)
        record["ts"] = time.time()
        TRACE_DIR.mkdir(parents=True, exist_ok=True)
        with _lock, (TRACE_DIR / f"{date.today().isoformat()}.jsonl").open("a", encoding="utf-8") as f:
            f.write(json.dumps(record, ensure_ascii=False, default=str) + "\n")
