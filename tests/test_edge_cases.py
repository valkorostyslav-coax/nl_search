import pytest

from nlsearch.exceptions import BadRequest
from nlsearch.pipeline import SearchRequest, run

from .conftest import TODAY
from .scenarios import P

pytestmark = pytest.mark.django_db


def search(query, **kw):
    return run(SearchRequest(query=query, today=TODAY, **kw))


def test_typo_in_city_is_corrected_and_disclosed(fake_claude):
    resp = search("studio in Lvov with kitchen")
    s = resp["searches"][0]
    assert s["params"]["city"] == "Lviv"
    assert any(i["code"] == "city_corrected" for i in s["issues"])
    city_chip = next(c for c in s["chips"] if c["group"] == "city")
    assert city_chip["origin"] == "Lvov"  # the chip shows what the user typed


def test_unsure_city_typo_asks_with_suggestions(fake_claude):
    fake_claude.script("flat in Ivano", [P(city="Ivano", property_types=["apartment"])])
    resp = search("flat in Ivano")
    c = resp["clarification"]
    assert c["kind"] == "unknown_city"
    assert [o["label"] for o in c["options"]] == ["Ivano-Frankivsk", "Search all cities"]
    resp = run(SearchRequest(query="", state=c["state"], option_id=c["options"][0]["id"], today=TODAY))
    assert resp["searches"][0]["params"]["city"] == "Ivano-Frankivsk"


def test_multiple_intents_run_as_separate_searches(fake_claude):
    resp = search("show upcoming bookings in Odesa and find a cheap studio there for next weekend")
    assert [s["resource"] for s in resp["searches"]] == ["bookings", "properties"]
    assert all(s["mode"] == "ready" for s in resp["searches"])


def test_no_matches_still_returns_filters_the_api_accepts(fake_claude, client):
    s = search("apartmnets in Kyiv with a pool")["searches"][0]
    assert s["params"] == {"city": "Kyiv", "property_type": "apartment", "amenities": "pool"}
    assert client.get(s["api_url"]).json()["count"] == 0
    # the UI offers to drop a filter; without the amenity there are hits
    assert client.get("/api/properties/?city=Kyiv&property_type=apartment").json()["count"] > 0


def test_numeric_contradiction_is_never_sent_to_the_api(fake_claude):
    resp = search("apartments in Kyiv between 3000 and 1500")
    assert resp["status"] == "needs_clarification" and "searches" not in resp


def test_contradictory_words_get_a_clarifying_question(fake_claude):
    resp = search("cheap luxury villa in Bukovel")
    assert resp["clarification"]["kind"] == "model_contradiction"
    assert resp["clarification"]["allow_free_text"]


def test_llm_value_outside_the_contract_is_dropped_not_sent(fake_claude):
    fake_claude.script(
        "villa with jacuzzi and pool", [P(property_types=["villa", "castle"], amenities=["jacuzzi", "pool"])]
    )
    s = search("villa with jacuzzi and pool")["searches"][0]
    assert s["params"] == {"property_type": "villa", "amenities": "pool"}
    assert {i["code"] for i in s["issues"]} == {"invalid_enum"}
    assert s["confidence"] < 0.92


def test_out_of_range_llm_numbers_are_clamped(fake_claude):
    fake_claude.script("mansion for 50 people", [P(guests=50, bedrooms_min=25)])
    s = search("mansion for 50 people")["searches"][0]
    assert s["params"] == {"guests": 20, "min_bedrooms": 10}


def test_unmappable_query_shows_the_classic_form(fake_claude):
    resp = search("what's the weather in Odesa tomorrow?")
    assert resp["status"] == "fallback" and resp["fallback"]["reason"] == "out_of_scope"


def test_empty_query_is_a_bad_request(fake_claude):
    with pytest.raises(BadRequest):
        search("   ")
