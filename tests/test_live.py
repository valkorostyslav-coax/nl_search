import os

import pytest

from nlsearch.pipeline import SearchRequest, run

pytestmark = [
    pytest.mark.django_db,
    # opt-in: calls the real model, which costs money
    pytest.mark.skipif(os.environ.get("NL_SEARCH_LIVE_TESTS") != "1", reason="set NL_SEARCH_LIVE_TESTS=1"),
]


def search(query):
    return run(SearchRequest(query=query))


def test_structured_query_is_translated():
    resp = search("2-bedroom apartments in Lviv under 2500 per night")
    assert resp["status"] == "ok"
    search_ = resp["searches"][0]
    assert search_["resource"] == "properties"
    assert search_["params"]["city"] == "Lviv" and search_["params"]["max_price"] == 2500


def test_bookings_are_routed_to_the_bookings_resource():
    resp = search("confirmed bookings in Kyiv")
    assert resp["status"] == "ok" and resp["searches"][0]["resource"] == "bookings"


def test_contradiction_needs_clarification():
    assert search("apartments in Kyiv between 3000 and 1500")["status"] == "needs_clarification"


def test_out_of_scope_falls_back_to_filters():
    assert search("what's the weather in Odesa tomorrow?")["status"] == "fallback"
