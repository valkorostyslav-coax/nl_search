from datetime import timedelta

import pytest

from listings.choices import BookingStatus
from listings.models import Booking, Property

from .conftest import TODAY

pytestmark = pytest.mark.django_db


def test_filters_combine(client):
    data = client.get("/api/properties/?city=lviv&property_type=apartment,studio&max_price=2500&amenities=wifi").json()
    assert data["count"] > 0
    for p in data["results"]:
        assert p["city"] == "Lviv" and p["property_type"] in ("apartment", "studio")
        assert p["price_per_night"] <= 2500 and "wifi" in p["amenities"]


def test_availability_excludes_only_blocking_bookings(client):
    prop = Property.objects.filter(city="Uzhhorod").first()
    start, end = TODAY + timedelta(days=200), TODAY + timedelta(days=203)
    url = f"/api/properties/?city=Uzhhorod&available_from={start}&available_to={end}&page_size=50"
    assert prop.id in [p["id"] for p in client.get(url).json()["results"]]

    Booking.objects.create(
        property=prop,
        guest_name="X",
        guests=1,
        check_in=start - timedelta(days=1),
        check_out=start + timedelta(days=1),
        status=BookingStatus.CANCELLED,
        total_price=1,
    )
    assert prop.id in [p["id"] for p in client.get(url).json()["results"]]

    Booking.objects.create(
        property=prop,
        guest_name="Y",
        guests=1,
        check_in=start - timedelta(days=1),
        check_out=start + timedelta(days=1),
        status=BookingStatus.CONFIRMED,
        total_price=1,
    )
    assert prop.id not in [p["id"] for p in client.get(url).json()["results"]]


def test_distance_filter_and_ordering(client):
    data = client.get("/api/properties/?lat=49.84&lng=24.03&radius_km=4").json()
    distances = [p["distance_km"] for p in data["results"]]
    assert distances and all(d <= 4 for d in distances) and distances == sorted(distances)


@pytest.mark.parametrize(
    "query",
    [
        "min_price=3000&max_price=1000",
        "amenities=jacuzzi",
        "radius_km=5",
        "available_from=2020-01-01&available_to=2020-01-03",
        "ordering=distance",
        "guests=0",
    ],
)
def test_api_validation_rejects_bad_params(client, query):
    assert client.get(f"/api/properties/?{query}").status_code == 400


def test_bookings_filters(client):
    data = client.get("/api/bookings/?status=cancelled,completed&min_total=5000&ordering=-total_price").json()
    totals = [b["total_price"] for b in data["results"]]
    assert totals == sorted(totals, reverse=True) and all(t >= 5000 for t in totals)
    assert {b["status"] for b in data["results"]} <= {"cancelled", "completed"}


def test_nl_search_endpoint(client, fake_claude):
    resp = client.post("/api/nl-search/", {"query": "confirmed bookings in Kyiv"}, content_type="application/json")
    assert resp.status_code == 200 and resp.json()["status"] == "ok"


def test_nl_search_endpoint_rejects_empty_query(client, fake_claude):
    resp = client.post("/api/nl-search/", {"query": ""}, content_type="application/json")
    assert resp.status_code == 400


def test_contract_endpoint(client):
    contract = client.get("/api/nl-search/contract/").json()
    assert set(contract["resources"]) == {"properties", "bookings"} and "Lviv" in contract["cities"]


def test_index_page_renders(client):
    assert b"Stayly" in client.get("/").content
