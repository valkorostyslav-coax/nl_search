from datetime import timedelta

import anthropic
import httpx2
import pytest

from nlsearch import constants
from nlsearch.exceptions import BadRequest
from nlsearch.pipeline import SearchRequest, run

from .conftest import TODAY
from .scenarios import SCENARIOS, P, check_expectation

pytestmark = pytest.mark.django_db


def search(query="", **kw):
    return run(SearchRequest(query=query, today=TODAY, **kw))


def answer(resp, *, label=None, text=None, location=None):
    c = resp["clarification"]
    option_id = next(o["id"] for o in c["options"] if o["label"] == label) if label else None
    return run(
        SearchRequest(query="", state=c["state"], option_id=option_id, answer=text, location=location, today=TODAY)
    )


# --- scenarios (scripted model)
def test_there_are_enough_scenarios():
    assert len(SCENARIOS) >= 10


@pytest.mark.parametrize("scenario", SCENARIOS, ids=lambda s: s.id)
def test_scenario(fake_claude, scenario):
    resp = search(scenario.query)
    assert check_expectation(scenario, resp) == []


@pytest.mark.parametrize("scenario", [s for s in SCENARIOS if s.expect["status"] == "ok"], ids=lambda s: s.id)
def test_scenario_api_url_is_accepted_by_the_rest_api(fake_claude, client, scenario):
    for s in search(scenario.query)["searches"]:
        assert client.get(s["api_url"]).status_code == 200, s["api_url"]


# --- request shape (budget & API usage)
def test_request_is_built_for_cost_latency_and_safety(fake_claude, settings):
    search("confirmed bookings in Kyiv")
    req = fake_claude.requests[0]
    assert req["model"] == settings.NL_SEARCH["MODEL"]
    assert req["output_config"] == {"effort": "low"}
    assert req["max_tokens"] == constants.MAX_TOKENS
    assert req["timeout"] == settings.NL_SEARCH["TIMEOUT_S"]
    assert req["tool_choice"] == {"type": "auto"}
    assert [t["name"] for t in req["tools"]] == [
        "search_properties",
        "search_bookings",
        "ask_clarification",
        "cannot_translate",
    ]
    assert req["system"][-1]["cache_control"] == {"type": "ephemeral"}  # tools + system prefix cached
    assert req["model"] == "claude-haiku-5-5"
    assert f"Today is {TODAY.isoformat()}" in req["messages"][0]["content"]


def test_cost_and_tokens_are_reported(fake_claude):
    resp = search("confirmed bookings in Kyiv")
    meta = resp["meta"]
    assert meta["llm_called"] and meta["tokens"]["input"] == 1900 and meta["tokens"]["cache_read"] == 1600
    assert meta["cost_usd"] == pytest.approx((1900 * 0.10 + 240 * 0.50 + 1600 * 0.01) / 1e6)
    assert not meta["over_budget"]


# --- clarification round trips
def test_ambiguous_resource_is_resolved_without_another_llm_call(fake_claude):
    first = search("Lviv in December")
    labels = [o["label"] for o in first["clarification"]["options"]]
    resp = answer(first, label=next(lbl for lbl in labels if lbl.startswith("Bookings")))
    assert resp["status"] == "ok"
    s = resp["searches"][0]
    assert s["resource"] == "bookings"
    assert s["params"]["check_in_from"] == f"{TODAY.year}-12-01" and s["params"]["city"] == "Lviv"
    assert resp["meta"]["cache"] == "resolved" and len(fake_claude.requests) == 1


def test_near_me_with_shared_location(fake_claude):
    first = search("pet-friendly cabin near me with a sauna")
    with pytest.raises(BadRequest):
        answer(first, label="📍 Use my current location")  # no location sent
    resp = answer(first, label="📍 Use my current location", location=(48.92, 24.71))
    assert resp["searches"][0]["params"]["radius_km"] == 5.0


def test_near_me_by_picking_a_city(fake_claude):
    resp = answer(search("pet-friendly cabin near me with a sauna"), label="Bukovel")
    params = resp["searches"][0]["params"]
    assert params["city"] == "Bukovel" and "lat" not in params


def test_numeric_contradiction_swap(fake_claude):
    resp = answer(search("apartments in Kyiv between 3000 and 1500"), label="Between ₴1 500 and ₴3 000")
    assert {"min_price": 1500, "max_price": 3000}.items() <= resp["searches"][0]["params"].items()


def test_numeric_contradiction_keep_upper_bound(fake_claude):
    resp = answer(search("apartments in Kyiv between 3000 and 1500"), label="At most ₴1 500")
    params = resp["searches"][0]["params"]
    assert params["max_price"] == 1500 and "min_price" not in params


def test_model_question_followup_option_goes_back_to_the_llm(fake_claude):
    resp = answer(search("cheap luxury villa in Bukovel"), label="Premium villas")
    assert len(fake_claude.requests) == 2
    assert "<user_answer>Premium villas</user_answer>" in fake_claude.requests[1]["messages"][0]["content"]
    params = resp["searches"][0]["params"]
    assert params["property_type"] == "villa" and "min_price" in params and "max_price" not in params


def test_model_question_free_text_answer(fake_claude):
    resp = answer(search("cheap luxury villa in Bukovel"), text="budget villas")
    assert resp["status"] == "ok" and "max_price" in resp["searches"][0]["params"]


def test_unknown_city_search_everywhere(fake_claude):
    resp = answer(search("beach house in Springfield"), label="Search all cities")
    assert resp["status"] == "ok" and "city" not in resp["searches"][0]["params"]


def test_tampered_state_is_rejected(fake_claude):
    first = search("Lviv in December")
    with pytest.raises(BadRequest):
        run(SearchRequest(query="", state=first["clarification"]["state"] + "x", option_id="o1", today=TODAY))


# --- caching
def test_exact_cache_hit_skips_the_llm(fake_claude):
    search("confirmed bookings in Kyiv")
    resp = search("  Confirmed   bookings in KYIV! ")
    assert resp["meta"]["cache"] == "exact" and resp["meta"]["cost_usd"] == 0
    assert resp["meta"]["saved_cost_usd"] > 0
    assert len(fake_claude.requests) == 1


def test_pattern_cache_reuses_translation_for_other_city_and_number(fake_claude):
    fake_claude.script(
        "cheap apartments in Lviv under 2000",
        [
            P(
                city="Lviv",
                property_types=["apartment"],
                price_max=2000,
                interpretation="Apartments in Lviv up to 2000",
                evidence={"city": "Lviv", "price_max": "under 2000"},
            )
        ],
    )
    search("cheap apartments in Lviv under 2000")
    resp = search("cheap apartments in Odesa under 1500")
    assert resp["meta"]["cache"] == "pattern" and len(fake_claude.requests) == 1
    s = resp["searches"][0]
    assert s["params"]["city"] == "Odesa" and s["params"]["max_price"] == 1500
    assert "Odesa" in s["interpretation"] and "1500" in s["interpretation"]


def test_ambiguous_numbers_are_not_cached_as_a_pattern(fake_claude):
    fake_claude.script("2 bedrooms for 2 guests in Lviv", [P(city="Lviv", bedrooms_min=2, guests=2)])
    fake_claude.script("3 bedrooms for 4 guests in Lviv", [P(city="Lviv", bedrooms_min=3, guests=4)])
    search("2 bedrooms for 2 guests in Lviv")
    resp = search("3 bedrooms for 4 guests in Lviv")
    assert resp["meta"]["cache"] == "miss" and resp["searches"][0]["params"]["guests"] == 4


def test_relative_dates_are_cached_as_relative(fake_claude):
    search("cheap place in Lviv this weekend for 2 people")
    later = TODAY + timedelta(days=7)
    resp = run(SearchRequest(query="cheap place in Lviv this weekend for 2 people", today=later))
    assert resp["meta"]["cache"] == "exact"
    assert resp["searches"][0]["params"]["available_from"] >= later.isoformat()


def test_absolute_dates_are_not_reused_on_another_day(fake_claude):
    q = "villa in Odesa from Dec 20 to Dec 23 for 6 guests"
    search(q)
    run(SearchRequest(query=q, today=TODAY - timedelta(days=1)))
    assert len(fake_claude.requests) == 2


def test_search_returns_the_rest_api_call_instead_of_results(fake_claude):
    s = search("confirmed bookings in Kyiv")["searches"][0]
    assert s["mode"] == "ready" and "results" not in s
    assert s["endpoint"] == "/api/bookings/"
    assert s["api_url"] == "/api/bookings/?status=confirmed&city=Kyiv"


# --- budget & failure fallbacks
def _req():
    return httpx2.Request("POST", "https://api.anthropic.com/v1/messages")


def test_timeout_falls_back_to_filters(fake_claude):
    fake_claude.errors.append(anthropic.APITimeoutError(request=_req()))
    resp = search("confirmed bookings in Kyiv")
    assert resp["status"] == "fallback" and resp["fallback"]["reason"] == "timeout"
    assert resp["meta"]["error"] == "timeout"


def test_rate_limit_falls_back(fake_claude):
    fake_claude.errors.append(
        anthropic.RateLimitError("slow down", response=httpx2.Response(429, request=_req()), body=None)
    )
    assert search("confirmed bookings in Kyiv")["fallback"]["reason"] == "rate_limited"


def test_bad_request_falls_back_without_retry(fake_claude):
    error = anthropic.BadRequestError("bad model", response=httpx2.Response(400, request=_req()), body=None)
    fake_claude.errors.append(error)
    assert search("confirmed bookings in Kyiv")["fallback"]["reason"] == "bad_request"
    assert len(fake_claude.requests) == 1


def test_missing_credentials_fall_back(fake_claude):
    fake_claude.errors.append(TypeError('"Could not resolve authentication method. Expected one of api_key..."'))
    assert search("confirmed bookings in Kyiv")["fallback"]["reason"] == "not_configured"


def test_refusal_falls_back(fake_claude):
    fake_claude.stop_reason = "refusal"
    assert search("confirmed bookings in Kyiv")["fallback"]["reason"] == "refused"


def test_too_long_query_is_rejected_before_the_llm(fake_claude):
    resp = search("villa " * 100)
    assert resp["fallback"]["reason"] == "query_too_long" and fake_claude.requests == []


def test_over_budget_is_flagged(fake_claude, settings):
    settings.NL_SEARCH = {**settings.NL_SEARCH, "COST_BUDGET_USD": 0.0001}
    resp = search("confirmed bookings in Kyiv")
    assert resp["meta"]["cost_usd"] > 0.0001 and resp["meta"]["over_budget"]


def test_text_instead_of_tool_call_falls_back(fake_claude):
    fake_claude.text_only = True
    assert search("confirmed bookings in Kyiv")["fallback"]["reason"] == "no_translation"


def test_malformed_tool_input_falls_back(fake_claude):
    fake_claude.script("bad", [{"name": "search_properties", "input": {"amenities": "pool", "confidence": "high"}}])
    assert search("bad")["fallback"]["reason"] == "malformed_output"


def test_low_confidence_fallback_keeps_prefill(fake_claude):
    fake_claude.script("hmm something in kyiv maybe", [P(city="Kyiv", confidence=0.4)])
    resp = search("hmm something in kyiv maybe")
    assert resp["status"] == "fallback" and resp["fallback"]["prefill"] == {"city": "Kyiv"}
    assert resp["fallback"]["resource"] == "properties"
