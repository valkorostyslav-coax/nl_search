from datetime import timedelta

import pytest

from listings.models import Property
from nlsearch.cities import match_city
from nlsearch.clarify import NeedsClarification
from nlsearch.ir import DateExpr, PropertySearch, SearchCall
from nlsearch.normalize import Context, normalize, price_band
from nlsearch.validate import validate

from .conftest import TODAY

pytestmark = pytest.mark.django_db
CTX = Context(today=TODAY)


def norm(**kw):
    return normalize(SearchCall(resource="properties", args=PropertySearch(**kw)), CTX)


# --- normalization
def test_cheap_means_bottom_third_of_that_city():
    n = norm(city="Lviv", price_level="budget")
    prices = sorted(Property.objects.filter(city="Lviv").values_list("price_per_night", flat=True))
    share = sum(p <= n.params["max_price"] for p in prices) / len(prices)
    assert 0.25 <= share <= 0.45
    assert "min_price" not in n.params


def test_premium_band_is_a_lower_bound():
    lo, hi, _ = price_band("premium", "Kyiv", [])
    assert lo and hi is None


def test_explicit_price_wins_over_price_word():
    n = norm(price_max=1000, price_level="premium")
    assert n.params == {"max_price": 1000}
    assert any("explicit price" in a for a in n.assumptions)


def test_near_me_without_location_asks():
    with pytest.raises(NeedsClarification) as exc:
        norm(near_me=True)
    assert exc.value.clarification.kind == "missing_location"


def test_near_me_with_location_uses_default_radius():
    n = normalize(
        SearchCall(resource="properties", args=PropertySearch(near_me=True)),
        Context(today=TODAY, location=(49.84, 24.03)),
    )
    assert n.params == {"lat": 49.84, "lng": 24.03, "radius_km": 5.0}


def test_long_window_is_flexible_not_filtered():
    n = norm(dates=DateExpr(preset="next_month"))
    assert "available_from" not in n.params
    assert n.notes and "flexible" in n.notes[0]["value"]


def test_past_window_is_not_filtered():
    n = norm(dates=DateExpr(preset="last_month"))
    assert "available_from" not in n.params
    assert "in the past" in n.assumptions[0]


# --- city matching
@pytest.mark.parametrize(
    ("raw", "city", "how"),
    [
        ("Lviv", "Lviv", "exact"),
        ("lviv", "Lviv", "exact"),
        ("Kiev", "Kyiv", "alias"),
        ("Львові", "Lviv", "alias"),
        ("Odessa", "Odesa", "alias"),
        ("Kharkuv", "Kharkiv", "fuzzy"),
        ("Bukovell", "Bukovel", "fuzzy"),
    ],
)
def test_city_matching(raw, city, how):
    m = match_city(raw)
    assert (m.city, m.how) == (city, how)


def test_unknown_city():
    m = match_city("Springfield")
    assert m.city is None and m.how == "unknown"


# --- validation
def test_out_of_range_numbers_are_clamped():
    r = validate("properties", {"min_bedrooms": 40, "min_rating": 7})
    assert r.params == {"min_bedrooms": 10, "min_rating": 5}
    assert {i.code for i in r.issues} == {"clamped"}


def test_invalid_enum_values_are_dropped_valid_ones_kept():
    r = validate("properties", {"amenities": "pool,jacuzzi"})
    assert r.params == {"amenities": "pool"}
    assert r.issues[0].code == "invalid_enum" and r.issues[0].data["dropped"] == ["jacuzzi"]


def test_unknown_param_is_dropped():
    r = validate("bookings", {"price_per_night": 100})
    assert r.params == {} and r.issues[0].code == "unknown_param"


def test_contradiction_is_blocking():
    r = validate("properties", {"min_price": 3000, "max_price": 1500})
    assert [i.code for i in r.blocking] == ["contradiction"]


def test_incomplete_geo_and_distance_ordering_are_dropped():
    r = validate("properties", {"radius_km": 3, "ordering": "distance"})
    assert r.params == {}
    assert {i.code for i in r.issues} == {"incomplete_geo", "ordering_needs_location"}


def test_stay_over_60_nights_is_dropped():
    r = validate(
        "properties", {"available_from": TODAY.isoformat(), "available_to": (TODAY + timedelta(days=90)).isoformat()}
    )
    assert "available_from" not in r.params and r.issues[0].code == "stay_too_long"
