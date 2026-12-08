"""Cached structured LLM calls (AGENTS.md: cache by model id + prompt version + input hash; validate output).

Usage:
    result = structured_call(model=..., prompt_version="step_verifier/v1", system=..., user=...,
                             output_model=MyPydanticModel, effort="low")
    result.output, result.cost_usd, result.cached
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import TypeVar

import anthropic
import yaml
from dotenv import load_dotenv
from pydantic import BaseModel, ValidationError

ROOT = Path(__file__).resolve().parents[2]
# A project .env (gitignored) wins over a stale key in the shell environment.
load_dotenv(ROOT / ".env", override=True)
CACHE_DIR = ROOT / ".cache" / "llm"
CONFIG = yaml.safe_load((Path(__file__).parent / "config.yaml").read_text(encoding="utf-8"))

T = TypeVar("T", bound=BaseModel)
SERVER_FALLBACK_MODELS = {"claude-opus-5-5", "claude-sonnet-5-5"}  # Haiku 5.5 has no server-side fallback
_client: anthropic.Anthropic | None = None


class LLMError(RuntimeError):
    """Raised when the model refuses or returns output that fails validation twice."""


@dataclass
class CallResult:
    output: BaseModel
    model: str
    prompt_version: str
    input_tokens: int
    output_tokens: int
    cost_usd: float
    cached: bool


def model_for(role: str) -> str:
    return CONFIG["models"][role]


def load_prompt(prompt_version: str) -> str:
    """prompt_version like 'step_verifier/v1' -> prompts/step_verifier/v1.md"""
    return (ROOT / "prompts" / f"{prompt_version}.md").read_text(encoding="utf-8")


CACHE_WRITE, CACHE_READ = 1.25, 0.10   # prompt-caching price multipliers on input (Anthropic published rates)


def _cost(model: str, input_tokens: int, output_tokens: int, cache_write: int = 0, cache_read: int = 0) -> float:
    price = CONFIG["prices"].get(model, {"input": 0.0, "output": 0.0})
    return ((input_tokens + CACHE_WRITE * cache_write + CACHE_READ * cache_read) * price["input"]
            + output_tokens * price["output"]) / 1_000_000


def _key(payload: dict) -> str:
    return hashlib.sha256(json.dumps(payload, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()


def structured_call(*, model: str, prompt_version: str, system: str, user: str, output_model: type[T],
                    effort: str = "low", max_tokens: int = 4000, repeat: int = 0) -> CallResult:
    """repeat > 0 makes a separate cache entry for the same request: an independent sample, used by evals to
    measure run-to-run variation. repeat 0 keeps the original key, so existing cache entries stay valid."""
    payload = {"model": model, "prompt_version": prompt_version, "system": system, "user": user,
               "schema": output_model.model_json_schema(), "effort": effort, "max_tokens": max_tokens}
    if repeat:
        payload["repeat"] = repeat
    path = CACHE_DIR / f"{_key(payload)}.json"
    if path.exists():
        hit = json.loads(path.read_text(encoding="utf-8"))
        return CallResult(output_model.model_validate(hit["output"]), hit.get("served_model", model), prompt_version,
                          hit["input_tokens"], hit["output_tokens"], 0.0, cached=True)

    global _client
    _client = _client or anthropic.Anthropic()
    in_tok = out_tok = c_write = c_read = 0
    last_error: Exception | None = None
    # The system prompt is marked for prompt caching: identical across an eval run, so long prompts (few-shot
    # examples) are paid in full once and at 10% after. Below the model's minimum cacheable length it is a no-op.
    # Outputs and the local cache key don't change.
    request = {"model": model, "max_tokens": max_tokens,
               "system": [{"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}],
               "messages": [{"role": "user", "content": user}],
               "output_format": output_model, "output_config": {"effort": effort}}
    for _attempt in range(2):  # retry once on invalid output, then fail explicitly
        if model in SERVER_FALLBACK_MODELS:
            # Anthropic-recommended default for these models: on a policy refusal the API re-runs the
            # request on a fallback model inside the same call. The served model is recorded below.
            response = _client.beta.messages.parse(**request, betas=["server-side-fallback-2026-07-01"],
                                                   fallbacks="default")
        else:
            response = _client.messages.parse(**request)
        served_model = getattr(response, "model", model)
        in_tok += response.usage.input_tokens
        out_tok += response.usage.output_tokens
        c_write += getattr(response.usage, "cache_creation_input_tokens", None) or 0
        c_read += getattr(response.usage, "cache_read_input_tokens", None) or 0
        if response.stop_reason == "refusal":
            raise LLMError(f"refusal: {getattr(response, 'stop_details', None)}")
        if response.stop_reason == "max_tokens":
            last_error = LLMError("hit max_tokens")
            continue
        try:
            output = response.parsed_output
            if output is None:
                raise LLMError("no parsed output")
            output = output_model.model_validate(output.model_dump())
        except (ValidationError, LLMError) as e:
            last_error = e
            continue
        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"output": output.model_dump(), "input_tokens": in_tok, "output_tokens": out_tok,
                                    "cache_write_tokens": c_write, "cache_read_tokens": c_read, "model": model, "served_model": served_model,
                                    "prompt_version": prompt_version}, ensure_ascii=False),
                        encoding="utf-8")
        return CallResult(output, served_model, prompt_version, in_tok, out_tok,
                          _cost(model, in_tok, out_tok, c_write, c_read), cached=False)
    raise LLMError(f"invalid output after retry: {last_error}")
