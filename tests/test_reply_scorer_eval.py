"""Reply-scorer eval helpers: the iteration subset and the paired comparison."""

from __future__ import annotations

import pytest

from evals import reply_scorer as ev
from evals.common import GOLD, PROCESSED, read_jsonl
from tutor_coach.taxonomy import REPLY_DIMENSIONS


@pytest.mark.skipif(not (PROCESSED / "replies_dev.jsonl").exists(), reason="run scripts/prepare_data.py first")
def test_iteration_subset_is_fixed_and_leaves_the_drill_check_alone():
    subset = ev.iter_dialogues()
    close = {r["item_id"] for r in read_jsonl(GOLD / "reply_drill_overlap_dev.jsonl") if r["dialogue_state"] == "close"}
    assert len(subset) == ev.ITER_DIALOGUES and not subset & close and subset == ev.iter_dialogues()


def _result(preds: list[str], gold: list[str]) -> dict:
    return {"predictions": [{"item_id": str(i), "gold": dict.fromkeys(REPLY_DIMENSIONS, g),
                             "pred": dict.fromkeys(REPLY_DIMENSIONS, p)} for i, (p, g) in enumerate(zip(preds, gold, strict=True))]}


def test_compare_detects_a_paired_gain():
    gold = ["No"] * 30 + ["Yes"] * 70
    base = _result(["Yes"] * 15 + ["No"] * 15 + ["No"] * 20 + ["Yes"] * 50, gold)   # misses half the No's
    new = _result(["No"] * 30 + ["Yes"] * 70, gold)                                   # perfect
    out = ev.compare(base, new, n=500)
    assert out["n"] == 100 and all(v["helps"] and v["diff"] > 0 for v in out["dimensions"].values())


def test_repeat_changes_cache_key_only_when_set(monkeypatch, tmp_path):
    from pydantic import BaseModel

    from tutor_coach import llm

    class Out(BaseModel):
        x: int

    keys = []
    monkeypatch.setattr(llm, "CACHE_DIR", tmp_path)
    monkeypatch.setattr(llm, "_key", lambda payload: keys.append(payload) or "k")
    (tmp_path / "k.json").write_text('{"output": {"x": 1}, "input_tokens": 1, "output_tokens": 1}')
    kw = {"model": "m", "prompt_version": "p/v1", "system": "s", "user": "u", "output_model": Out}
    llm.structured_call(**kw)
    llm.structured_call(**kw, repeat=1)
    assert "repeat" not in keys[0] and keys[1]["repeat"] == 1


def test_clean_report_sets_aside_debatable_labels():
    from evals import reply_scorer as ev

    dims = ev.REPLY_DIMENSIONS
    preds = [{"item_id": "a", "gold": dict.fromkeys(dims, "No"), "pred": dict.fromkeys(dims, "No")},
             {"item_id": "b", "gold": dict.fromkeys(dims, "Yes"), "pred": dict.fromkeys(dims, "No")}]
    review = {"a": dict.fromkeys(dims, "clear"), "b": dict.fromkeys(dims, "debatable")}
    rep = ev.clean_report(preds, review)[dims[0]]
    assert rep["raw"]["precision_no"] == 0.5 and rep["clean"]["precision_no"] == 1.0 and rep["set_aside"] == 1
    assert rep["clean"]["n"] == 1 and rep["clean"]["f1_no"] == 1.0


def test_label_review_message_shows_gold_but_no_prediction():
    import importlib.util
    from pathlib import Path

    spec = importlib.util.spec_from_file_location(
        "review_reply_labels", Path(__file__).resolve().parents[1] / "scripts" / "review_reply_labels.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    item = {"dialogue": "Tutor: hi", "reply": "Look at step 2.", "reference_solution": "ref",
            "gold": dict.fromkeys(mod.REPLY_DIMENSIONS, "Yes"), "pred": {"x": "No"}}
    text = mod.message(item)
    assert "Look at step 2." in text and "<reference_solution>" in text and "Mistake_Location: Yes" in text
    assert "pred" not in text and "No" not in text


def test_system_prompt_is_cached_and_cache_tokens_are_priced(monkeypatch):
    from types import SimpleNamespace

    from pydantic import BaseModel

    from tutor_coach import llm

    class Out(BaseModel):
        x: int

    sent = {}

    def parse(**req):
        sent.update(req)
        usage = SimpleNamespace(input_tokens=100, output_tokens=10, cache_creation_input_tokens=0,
                                cache_read_input_tokens=1000)
        return SimpleNamespace(model="m", usage=usage, stop_reason="end_turn", parsed_output=Out(x=1))

    monkeypatch.setattr(llm, "_client", SimpleNamespace(messages=SimpleNamespace(parse=parse)))
    monkeypatch.setitem(llm.CONFIG["prices"], "m", {"input": 1.0, "output": 10.0})
    res = llm.structured_call(model="m", prompt_version="p/v1", system="s", user="u", output_model=Out)
    assert sent["system"] == [{"type": "text", "text": "s", "cache_control": {"type": "ephemeral"}}]
    assert res.cost_usd == (100 + 0.1 * 1000 + 10 * 10) / 1_000_000
