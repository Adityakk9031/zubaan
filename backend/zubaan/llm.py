"""Sarvam Token Factory chat completions via the OpenAI SDK, returning validated JSON.

Policy: primary model -> on bad JSON / validation error retry once -> fallback model.
Every successful reply is cached by hash of (model, messages, params).
"""
from __future__ import annotations

import json
import logging
import re
from typing import TypeVar

from openai import OpenAI
from pydantic import BaseModel, ValidationError

from . import cache
from .config import get_settings, require_api_key
from .mock import load_fixture

log = logging.getLogger(__name__)
T = TypeVar("T", bound=BaseModel)


class LLMError(RuntimeError):
    pass


def _client(base_url: str) -> OpenAI:
    # The SDK sends "Authorization: Bearer <key>", which Sarvam accepts.
    return OpenAI(api_key=require_api_key(), base_url=base_url,
                  default_headers={"api-subscription-key": require_api_key()})


def parse_json(text: str) -> dict:
    """Pull a JSON object out of a reply that may have ``` fences or prose around it."""
    if not text:
        raise ValueError("empty reply")
    t = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip(), flags=re.S)
    try:
        return json.loads(t)
    except json.JSONDecodeError:
        start, end = t.find("{"), t.rfind("}")
        if start == -1 or end <= start:
            raise
        return json.loads(t[start : end + 1])


def _params() -> dict:
    s = get_settings()
    params: dict = {"temperature": 0, "max_tokens": s.llm_max_tokens,
                    "response_format": {"type": "json_object"}}
    if s.llm_reasoning_effort:
        params["reasoning_effort"] = s.llm_reasoning_effort
    return params


def _complete(base_url: str, model: str, messages: list[dict]) -> tuple[str, str, bool]:
    """Returns (content, cache_key, from_cache)."""
    params = _params()
    key = cache.make_key("llm", base_url, model, messages, params)
    hit = cache.get_json("llm", key)
    if hit is not None:
        return hit["content"], key, True

    resp = _client(base_url).chat.completions.create(model=model, messages=messages, **params)
    choice = resp.choices[0]
    content = choice.message.content or ""
    if not content and choice.finish_reason == "length":
        raise ValueError("reply cut off (finish_reason=length); raise LLM_MAX_TOKENS or lower reasoning")
    return content, key, False


def chat_json(messages: list[dict], schema: type[T], mock_fixture: str) -> T:
    """Primary model; on bad JSON retry once (with the error fed back); then fallback model."""
    s = get_settings()
    if s.mock:
        raw = load_fixture("llm", mock_fixture)
        return schema.model_validate(raw if isinstance(raw, dict) else parse_json(raw))

    plan: list[tuple[str, str, list[dict]]] = [(s.llm_base_url, s.llm_model, messages)]
    errors: list[str] = []
    while plan:
        base_url, model, msgs = plan.pop(0)
        content = ""
        try:
            content, key, from_cache = _complete(base_url, model, msgs)
            parsed = schema.model_validate(parse_json(content))
            if not from_cache:  # only cache replies that validated
                cache.set_json("llm", key, {"model": model, "content": content})
            return parsed
        except (ValueError, ValidationError) as e:  # JSONDecodeError is a ValueError
            log.warning("LLM %s gave bad JSON: %s", model, e)
            errors.append(f"{model}: {e}")
            if len(errors) == 1:
                plan.append((base_url, model, msgs + [
                    {"role": "assistant", "content": content or "(empty)"},
                    {"role": "user", "content": f"That was not valid JSON for the schema ({str(e)[:300]}). "
                                                "Reply with ONLY the corrected JSON object."},
                ]))
            elif len(errors) == 2 and s.llm_fallback_model:
                plan.append((s.llm_fallback_base_url, s.llm_fallback_model, messages))
    raise LLMError("All LLM attempts failed: " + " | ".join(errors))
