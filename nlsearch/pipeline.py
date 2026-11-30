from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from datetime import date
from typing import Any
from urllib.parse import urlencode

from django.conf import settings
from django.core import signing
from django.utils import timezone

from . import cache as tcache
from .chips import build_chips, money
from .clarify import Clarification, NeedsClarification, number_options, option, patch
from .constants import (
    CONFIDENCE_FALLBACK,
    FALLBACK_MESSAGES,
    MAX_MODEL_OPTIONS,
    MAX_QUERY_CHARS,
    NO_FILTERS_CONFIDENCE,
    PARAM_TO_IR,
    SEVERITY_FACTOR,
    STATE_MAX_AGE_S,
    STATE_SALT,
    UNMAPPED_FACTOR,
    UNMAPPED_FLOOR,
)
from .contract import RESOURCES
from .exceptions import BadRequest, TranslatorError
from .ir import DateExpr, SearchCall, Translation
from .llm import ClaudeTranslator, TranslatorResult, Usage
from .normalize import Context, normalize
from .validate import Issue, validate

log = logging.getLogger(__name__)


@dataclass
class SearchRequest:
    query: str
    location: tuple[float, float] | None = None
    state: str | None = None  # signed clarification state
    option_id: str | None = None
    answer: str | None = None
    today: date | None = None


def translate_cached(query: str, today: date, followup: tuple[str, str] | None = None) -> tuple[TranslatorResult, str]:
    """Translate via the cache: exact text, then pattern, then the LLM.

    Args:
        query: The user's free text.
        today: Reference date.
        followup: ``(question, answer)`` from a clarification.

    Returns:
        The result and ``"exact"``, ``"pattern"`` or ``"miss"``.

    Raises:
        TranslatorError: The LLM call failed (never cached).
    """
    namespace = settings.NL_SEARCH["MODEL"]
    norm = tcache.normalize_query(query)
    exact_text = norm if not followup else f"{norm}||{followup[0]}||{tcache.normalize_query(followup[1])}"

    hit = tcache.get_exact(exact_text, namespace, today)
    if hit:
        return _from_payload(hit), "exact"

    template_text, entities = tcache.mask(norm) if not followup else (norm, [])
    if entities:
        hit = tcache.get_pattern(template_text, namespace)
        realized = tcache.realize(hit["translation"], entities) if hit else None
        if hit and realized is not None:
            return _from_payload({**hit, "translation": realized}), "pattern"

    result = ClaudeTranslator().translate(query, today, followup)
    payload: dict[str, Any] = {
        "translation": result.translation.to_json(),
        "usage": result.usage.as_dict(),
        "raw_tool_calls": result.raw_tool_calls,
    }
    dated = result.translation.is_date_dependent
    tcache.set_exact(exact_text, namespace, today, payload, dated)
    if entities and not dated:
        template = tcache.templatize(payload["translation"], entities)
        if template is not None:
            tcache.set_pattern(template_text, namespace, {**payload, "translation": template})
    return result, "miss"


def _from_payload(payload: dict) -> TranslatorResult:
    return TranslatorResult(
        Translation.from_json(payload["translation"]), Usage(**payload["usage"]), payload.get("raw_tool_calls", [])
    )


# Clarifications: the pending translation is signed and sent back
def _clarification_response(query: str, translation: Translation, c: Clarification) -> dict:
    state = signing.dumps(
        {
            "q": query,
            "t": translation.to_json(),
            "question": c.question,
            "opts": {o.id: o.action for o in c.options},
        },
        salt=STATE_SALT,
        compress=True,
    )
    return {
        "status": "needs_clarification",
        "clarification": {
            "kind": c.kind,
            "question": c.question,
            "options": [o.public() for o in c.options],
            "allow_free_text": c.allow_free_text,
            "state": state,
        },
    }


def _apply_action(translation: Translation, action: dict, req: SearchRequest) -> Translation:
    kind, idx = action["type"], action.get("search", 0)
    searches = list(translation.searches)
    if kind == "select":
        chosen = searches[idx]
        chosen.args = chosen.args.model_copy(update={"alternative_reading": False})
        searches = [chosen]
    elif kind == "patch":
        changes = dict(action["set"])
        if isinstance(changes.get("dates"), dict):
            changes["dates"] = DateExpr.model_validate(changes["dates"])
        searches[idx].args = searches[idx].args.model_copy(update=changes)
    elif kind == "use_location":
        if req.location is None:
            raise BadRequest("This option needs the browser location (send `location`).")
    else:
        raise BadRequest(f"Unknown action {kind!r}")
    return Translation(searches=searches)


def _contradiction(issue: Issue, call: SearchCall, idx: int, params: dict) -> Clarification:
    low, high = issue.data["low"], issue.data["high"]
    lo_v, hi_v = params[low], params[high]
    fmt = money if low in ("min_price", "min_total") else str
    if low == "check_in_from":
        d = call.args.dates
        options = [patch(f"Between {hi_v} and {lo_v}", idx, dates={"start": d.end, "end": d.start} if d else None)]
    else:
        ir_lo, ir_hi = PARAM_TO_IR[low], PARAM_TO_IR[high]
        swapped = {ir_lo: getattr(call.args, ir_hi), ir_hi: getattr(call.args, ir_lo)}
        options = [
            patch(f"Between {fmt(hi_v)} and {fmt(lo_v)}", idx, **swapped),
            patch(f"At most {fmt(hi_v)}", idx, **{ir_lo: None}),
            patch(f"At least {fmt(lo_v)}", idx, **{ir_hi: None}),
        ]
    return Clarification("contradiction", f"{issue.message} Which did you mean?", number_options(options))


def _unknown_city(issue: Issue, idx: int) -> Clarification:
    candidates = issue.data.get("candidates") or []
    options = [patch(c, idx, city=c) for c in candidates] + [patch("Search all cities", idx, city=None)]
    question = f"We have no listings in “{issue.data['raw']}”." + (" Did you mean:" if candidates else "")
    return Clarification("unknown_city", question, number_options(options))


def score_confidence(model_conf: float, issues: list[Issue], unmapped: list[str], params: dict) -> float:
    """Model confidence lowered by validation issues and unmapped words.

    Args:
        model_conf: Confidence the model reported (0-1).
        issues: Validation issues; each lowers it by its severity.
        unmapped: Query words no filter could express.
        params: Final params; with none, a search lists everything.

    Returns:
        Confidence in 0-1, rounded to 2 decimals.
    """
    conf = min(max(model_conf, 0.0), 1.0)
    for issue in issues:
        conf *= SEVERITY_FACTOR.get(issue.severity, 1.0)
    conf *= max(UNMAPPED_FLOOR, UNMAPPED_FACTOR ** len(unmapped))
    if not params:
        conf = min(conf, NO_FILTERS_CONFIDENCE)
    return round(conf, 2)


def _process_search(idx: int, call: SearchCall, ctx: Context) -> dict:
    resource = RESOURCES[call.resource]
    norm = normalize(call, Context(ctx.today, ctx.location, idx))
    report = validate(call.resource, norm.params)

    for issue in report.blocking:
        if issue.code == "contradiction":
            raise NeedsClarification(_contradiction(issue, call, idx, report.params))
        raise NeedsClarification(_unknown_city(issue, idx))

    params = report.params
    confidence = score_confidence(call.args.confidence, report.issues, call.args.unmapped_terms, params)
    query_string = urlencode({k: str(v).lower() if isinstance(v, bool) else v for k, v in params.items()})
    entry: dict[str, Any] = {
        "resource": call.resource,
        "resource_label": resource.label,
        "endpoint": resource.path,
        "interpretation": call.args.interpretation,
        "params": params,
        "api_url": f"{resource.path}?{query_string}" if query_string else resource.path,
        "chips": build_chips(call.resource, params, norm.origins, norm.derivations, norm.notes, ctx.today),
        "confidence": confidence,
        "issues": [i.as_dict() for i in report.issues],
        "assumptions": norm.assumptions,
        "unmapped_terms": call.args.unmapped_terms,
    }
    if confidence < CONFIDENCE_FALLBACK:
        entry.update(mode="fallback", fallback_reason="low_confidence")
    else:
        entry["mode"] = "ready"  # the client fetches results from ``api_url``
    return entry


def _fallback(reason: str, message: str, resource: str | None = None, prefill: dict | None = None) -> dict:
    return {
        "status": "fallback",
        "fallback": {"reason": reason, "message": message, "resource": resource, "prefill": prefill or {}},
    }


def build_response(query: str, translation: Translation, ctx: Context) -> dict:
    """Turn a translation into searches, a clarification or a fallback.

    Args:
        query: Original query (kept in clarification state).
        translation: Parsed LLM output.
        ctx: Today and browser location.

    Returns:
        Response dict with ``status`` ``ok`` / ``needs_clarification`` /
        ``fallback``.
    """
    if translation.rejection:
        r = translation.rejection
        resource = r.suggested_resource if r.suggested_resource in RESOURCES else None
        return _fallback(r.reason, r.explanation, resource)

    if translation.clarification:
        c = translation.clarification
        options = [option(o, {"type": "followup", "answer": o}) for o in c.options[:MAX_MODEL_OPTIONS]]
        model_question = Clarification(f"model_{c.reason}", c.question, number_options(options), allow_free_text=True)
        return _clarification_response(query, translation, model_question)

    if not translation.searches:
        return _fallback("no_translation", "We could not turn that into filters. Use the filters below.")

    alternatives = [i for i, s in enumerate(translation.searches) if s.args.alternative_reading]
    if len(alternatives) >= 2:
        readings = [
            option(
                f"{RESOURCES[translation.searches[i].resource].label}: {translation.searches[i].args.interpretation}",
                {"type": "select", "search": i},
            )
            for i in alternatives
        ]
        question = Clarification(
            "ambiguous_resource", "Your search could mean different things:", number_options(readings)
        )
        return _clarification_response(query, translation, question)

    try:
        searches = [_process_search(idx, call, ctx) for idx, call in enumerate(translation.searches)]
    except NeedsClarification as nc:
        return _clarification_response(query, translation, nc.clarification)

    if all(s["mode"] == "fallback" for s in searches):
        first = searches[0]
        message = "We are not sure we understood. Check the filters we pre-filled below."
        return {
            **_fallback(first["fallback_reason"], message, first["resource"], first["params"]),
            "searches": searches,
        }
    return {"status": "ok", "searches": searches}


def _resume(req: SearchRequest, today: date, ctx: Context) -> tuple[str, dict, TranslatorResult | None, str]:
    """Answer a clarification: apply the action or ask the LLM again."""
    try:
        state = signing.loads(req.state or "", salt=STATE_SALT, max_age=STATE_MAX_AGE_S)
    except signing.BadSignature as exc:
        raise BadRequest("Clarification expired or was tampered with; please search again.") from exc
    query = state["q"]
    if req.option_id:
        if req.option_id not in state["opts"]:
            raise BadRequest("Unknown option.")
        action = state["opts"][req.option_id]
    elif req.answer and req.answer.strip():
        action = {"type": "followup", "answer": req.answer.strip()[:MAX_QUERY_CHARS]}
    else:
        raise BadRequest("Pick an option or type an answer.")

    if action["type"] == "followup":
        result, cache_state = translate_cached(query, today, (state["question"], action["answer"]))
        return query, build_response(query, result.translation, ctx), result, cache_state
    translation = _apply_action(Translation.from_json(state["t"]), action, req)
    return query, build_response(query, translation, ctx), None, "resolved"


def _meta(result: TranslatorResult | None, cache_state: str, latency_ms: int, today: date, error: str) -> dict:
    cfg = settings.NL_SEARCH
    usage = result.usage if result else Usage()
    llm_called = cache_state == "miss"
    billed = usage if llm_called else Usage(model=usage.model)
    over_budget = latency_ms > cfg["LATENCY_BUDGET_MS"] or billed.cost_usd > cfg["COST_BUDGET_USD"]
    return {
        "model": usage.model or cfg["MODEL"],
        "cache": cache_state,
        "llm_called": llm_called,
        "latency_ms": latency_ms,
        "llm_latency_ms": billed.latency_ms,
        "tokens": {
            "input": billed.input_tokens,
            "output": billed.output_tokens,
            "cache_read": billed.cache_read_tokens,
            "cache_write": billed.cache_write_tokens,
        },
        "cost_usd": billed.cost_usd,
        "saved_cost_usd": usage.cost_usd if cache_state in ("exact", "pattern") else 0.0,
        "budget": {"latency_ms": cfg["LATENCY_BUDGET_MS"], "cost_usd": cfg["COST_BUDGET_USD"]},
        "over_budget": over_budget,
        "today": today.isoformat(),
        "error": error,
    }


def _warn_over_budget(query: str, meta: dict) -> None:
    if meta["over_budget"]:
        log.warning("NL search over budget: %sms $%.5f for %r", meta["latency_ms"], meta["cost_usd"], query)


def run(req: SearchRequest) -> dict:
    """Handle a new query or a clarification answer end to end.

    Args:
        req: Query or signed clarification state with the user's choice.

    Returns:
        Response dict with ``status``, ``searches`` / ``clarification`` /
        ``fallback``, ``query`` and ``meta`` (cache, latency, cost).

    Raises:
        BadRequest: Empty query, tampered state or an invalid option.
    """
    started = time.perf_counter()
    today = req.today or timezone.localdate()
    ctx = Context(today=today, location=req.location)
    query = (req.query or "").strip()
    result: TranslatorResult | None = None
    cache_state, error = "none", ""

    try:
        if req.state:
            query, response, result, cache_state = _resume(req, today, ctx)
        elif not query:
            raise BadRequest("Type something to search for.")
        elif len(query) > MAX_QUERY_CHARS:
            response = _fallback("query_too_long", f"Please keep searches under {MAX_QUERY_CHARS} characters.")
        else:
            result, cache_state = translate_cached(query, today)
            response = build_response(query, result.translation, ctx)
    except TranslatorError as exc:
        log.warning("Translation failed: %s", exc)
        error = exc.code
        message = FALLBACK_MESSAGES.get(exc.code, "Smart search failed.")
        response = _fallback(exc.code, f"{message} Use the filters below instead.")

    latency_ms = int((time.perf_counter() - started) * 1000)
    response["query"] = query
    response["meta"] = _meta(result, cache_state, latency_ms, today, error)
    _warn_over_budget(query, response["meta"])
    return response
