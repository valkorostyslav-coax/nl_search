from __future__ import annotations

import time
from dataclasses import asdict, dataclass, field
from datetime import date
from typing import Any, Protocol

import anthropic
from django.conf import settings
from pydantic import ValidationError

from .constants import MAX_RETRIES, MAX_TOKENS, PRICING, TOKENS_PER_PRICE_UNIT
from .contract import known_cities
from .exceptions import TranslatorError
from .ir import TOOL_TO_RESOURCE, CannotTranslate, ClarifyCall, SearchCall, Translation
from .prompts import STATIC_SYSTEM, cities_block, user_message
from .tools import TOOLS


@dataclass
class Usage:
    model: str = ""
    input_tokens: int = 0
    output_tokens: int = 0
    cache_read_tokens: int = 0
    cache_write_tokens: int = 0
    latency_ms: int = 0
    cost_usd: float = 0.0

    def as_dict(self) -> dict:
        return asdict(self)


@dataclass
class TranslatorResult:
    translation: Translation
    usage: Usage
    raw_tool_calls: list[dict] = field(default_factory=list)


class Translator(Protocol):
    name: str

    def translate(self, query: str, today: date, followup: tuple[str, str] | None = None) -> TranslatorResult: ...


def estimate_cost(model: str, usage: Usage) -> float:
    """Estimate the USD cost of one call from its token usage.

    Args:
        model: Model that served the request (may be a fallback).
        usage: Token counts from the response.

    Returns:
        Cost in USD, rounded to 6 decimals.
    """
    price_in, price_out, price_read, price_write = PRICING.get(model, PRICING["claude-opus-5-5"])
    total = (
        usage.input_tokens * price_in
        + usage.output_tokens * price_out
        + usage.cache_read_tokens * price_read
        + usage.cache_write_tokens * price_write
    )
    return round(total / TOKENS_PER_PRICE_UNIT, 6)


def translation_from_calls(calls: list[dict]) -> Translation:
    """Parse raw tool calls into the IR.

    Args:
        calls: ``{"name": ..., "input": ...}`` dicts from the response.

    Returns:
        The parsed translation.

    Raises:
        TranslatorError: A call has an unknown tool or a malformed input.
    """
    translation = Translation()
    try:
        for call in calls:
            name, payload = call["name"], call["input"]
            if name in TOOL_TO_RESOURCE:
                translation.searches.append(SearchCall.from_tool(name, payload))
            elif name == "ask_clarification":
                translation.clarification = ClarifyCall.model_validate(payload)
            elif name == "cannot_translate":
                translation.rejection = CannotTranslate.model_validate(payload)
            else:
                raise TranslatorError("malformed_output", f"unknown tool {name!r}")
    except ValidationError as exc:
        raise TranslatorError("malformed_output", str(exc).splitlines()[0]) from exc
    return translation


_client: anthropic.Anthropic | None = None


def build_client() -> anthropic.Anthropic:
    """Return a shared client; credentials come from the environment."""
    global _client
    if _client is None:
        cfg = settings.NL_SEARCH
        _client = anthropic.Anthropic(timeout=cfg["TIMEOUT_S"], max_retries=MAX_RETRIES)
    return _client


class ClaudeTranslator:
    name = "claude"

    def __init__(self, client: Any = None):
        self.cfg = settings.NL_SEARCH
        self.client = client or build_client()

    def _request(self, query: str, today: date, followup: tuple[str, str] | None) -> dict:
        cities = {"type": "text", "text": cities_block(known_cities()), "cache_control": {"type": "ephemeral"}}
        kwargs: dict[str, Any] = {
            "model": self.cfg["MODEL"],
            "max_tokens": MAX_TOKENS,
            "system": [{"type": "text", "text": STATIC_SYSTEM}, cities],
            "tools": TOOLS,
            # forced tool_choice (any/tool) is rejected by current models
            "tool_choice": {"type": "auto"},
            "output_config": {"effort": self.cfg["EFFORT"]},
            "messages": [{"role": "user", "content": user_message(query, today, followup)}],
            "timeout": self.cfg["TIMEOUT_S"],
        }
        return kwargs

    def _call(self, kwargs: dict) -> Any:
        try:
            return self.client.messages.create(**kwargs)
        except anthropic.APITimeoutError as exc:
            raise TranslatorError("timeout") from exc
        except anthropic.RateLimitError as exc:
            raise TranslatorError("rate_limited") from exc
        except (anthropic.AuthenticationError, anthropic.PermissionDeniedError) as exc:
            raise TranslatorError("not_configured", "invalid API credentials") from exc
        except anthropic.BadRequestError as exc:
            raise TranslatorError("bad_request", exc.message[:160]) from exc
        except anthropic.APIStatusError as exc:
            raise TranslatorError("upstream_error", f"HTTP {exc.status_code}") from exc
        except anthropic.APIConnectionError as exc:
            raise TranslatorError("connection") from exc
        except anthropic.AnthropicError as exc:
            raise TranslatorError("upstream_error", str(exc)[:120]) from exc
        except TypeError as exc:
            # the SDK raises TypeError when no credentials are configured
            if "authentication" not in str(exc).lower():
                raise
            raise TranslatorError("not_configured", "no Anthropic credentials found") from exc

    def translate(self, query: str, today: date, followup: tuple[str, str] | None = None) -> TranslatorResult:
        """Translate one query (optionally with a clarification answer).

        Args:
            query: The user's free text.
            today: Reference date the model resolves explicit dates with.
            followup: ``(question, answer)`` from a clarification.

        Returns:
            Parsed translation, usage and the raw tool calls.

        Raises:
            TranslatorError: The call failed or returned nothing usable.
        """
        kwargs = self._request(query, today, followup)
        started = time.perf_counter()
        response = self._call(kwargs)
        latency_ms = int((time.perf_counter() - started) * 1000)

        model = getattr(response, "model", None) or kwargs["model"]
        u = response.usage
        usage = Usage(
            model=model,
            input_tokens=u.input_tokens or 0,
            output_tokens=u.output_tokens or 0,
            cache_read_tokens=getattr(u, "cache_read_input_tokens", 0) or 0,
            cache_write_tokens=getattr(u, "cache_creation_input_tokens", 0) or 0,
            latency_ms=latency_ms,
        )
        usage.cost_usd = estimate_cost(model, usage)

        if response.stop_reason == "refusal":
            raise TranslatorError("refused")
        if response.stop_reason == "max_tokens":
            raise TranslatorError("truncated", "max_tokens reached")

        calls = [{"name": b.name, "input": b.input} for b in response.content if b.type == "tool_use"]
        return TranslatorResult(translation_from_calls(calls), usage, calls)
