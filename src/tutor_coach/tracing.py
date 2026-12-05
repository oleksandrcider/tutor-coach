"""Tracing: one JSON line per component call in .cache/traces/<date>.jsonl, plus Langfuse when configured.

`span(component, input_id, **attrs)` records component, input id, prompt version, model, latency and token
counts (add-component skill). Spans opened inside another span share its `trace_id` and record its `span_id` as `parent_id`,
so one drill or assessment run by `tutor_coach.pipeline` is one trace locally as well as in Langfuse; with export on,
each local record also stores `langfuse_trace_id`. A cache hit is exported with cost 0. Callers add fields to the yielded dict (tokens, cost, verdict...).

Langfuse export is on when LANGFUSE_PUBLIC_KEY and LANGFUSE_SECRET_KEY are set (.env; LANGFUSE_BASE_URL for a
non-default region). A span with a `model` becomes a Langfuse *generation* (model, token usage, cost); others
become plain spans; nested spans nest in Langfuse too. Only the record's metadata is sent — no drill text or
tutor answers — unless LANGFUSE_CAPTURE_IO=true (then callers may set record["input"] / record["output"]).
The local JSON lines are always written, so tracing works without Langfuse.
"""

from __future__ import annotations

import atexit
import json
import os
import threading
import time
import uuid
from contextlib import contextmanager, nullcontext
from contextvars import ContextVar
from datetime import date
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / ".env", override=True)
TRACE_DIR = ROOT / ".cache" / "traces"
_lock = threading.Lock()
_langfuse = None          # lazily created client; False = disabled
_current: ContextVar[tuple[str, str] | None] = ContextVar("span", default=None)   # (trace_id, span_id)


def langfuse_client():
    """The Langfuse client, or None when keys are missing (export off)."""
    global _langfuse
    if _langfuse is None:
        if os.getenv("LANGFUSE_PUBLIC_KEY") and os.getenv("LANGFUSE_SECRET_KEY"):
            from langfuse import Langfuse
            _langfuse = Langfuse()
            atexit.register(_langfuse.flush)
        else:
            _langfuse = False
    return _langfuse or None


def _export(obs, record: dict) -> None:
    capture_io = os.getenv("LANGFUSE_CAPTURE_IO", "").lower() == "true"
    meta = {k: v for k, v in record.items() if k not in ("input", "output")}
    update: dict = {"metadata": meta, "version": record.get("prompt_version")}
    if capture_io:
        update |= {"input": record.get("input"), "output": record.get("output")}
    if record.get("status") == "error":
        update |= {"level": "ERROR", "status_message": record.get("error")}
    if "model" in record:
        update["model"] = record.get("served_model") or record["model"]
        if "input_tokens" in record or "output_tokens" in record:
            update["usage_details"] = {"input": int(record.get("input_tokens", 0)),
                                       "output": int(record.get("output_tokens", 0))}
        if "cost_usd" in record:   # 0 for a cache hit, so Langfuse doesn't price tokens that weren't spent
            update["cost_details"] = {"total": float(record["cost_usd"] or 0.0)}
    obs.update(**{k: v for k, v in update.items() if v is not None})


@contextmanager
def span(component: str, input_id: str, **attrs):
    parent = _current.get()
    span_id = uuid.uuid4().hex[:16]
    trace_id = parent[0] if parent else span_id
    record = {"component": component, "input_id": input_id, "trace_id": trace_id, "span_id": span_id,
              "parent_id": parent[1] if parent else None, **attrs}
    token = _current.set((trace_id, span_id))
    client = langfuse_client()
    observation = (client.start_as_current_observation(name=component,
                                                       as_type="generation" if "model" in attrs else "span")
                   if client else nullcontext())
    start = time.perf_counter()
    with observation as obs:
        if obs is not None:
            record["langfuse_trace_id"] = getattr(client, "get_current_trace_id", lambda: None)()
        try:
            yield record          # callers add model, prompt_version, tokens, output summary
            record.setdefault("status", "ok")   # a caller may record a handled error
        except Exception as e:
            record["status"] = "error"
            record["error"] = repr(e)
            raise
        finally:
            record["latency_ms"] = round(1000 * (time.perf_counter() - start), 1)
            record["ts"] = time.time()
            _current.reset(token)
            if obs is not None:
                _export(obs, record)
            TRACE_DIR.mkdir(parents=True, exist_ok=True)
            with _lock, (TRACE_DIR / f"{date.today().isoformat()}.jsonl").open("a", encoding="utf-8") as f:
                f.write(json.dumps(record, ensure_ascii=False, default=str) + "\n")
