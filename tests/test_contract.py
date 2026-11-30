import pytest
from django.urls import reverse

from listings.choices import AmenityCode, BookingStatus, PropertyType
from listings.constants import BOOKING_ORDERING, PROPERTY_ORDERING
from listings.filters import BookingFilter, PropertyFilter
from nlsearch.contract import BOOKINGS, PROPERTIES, RESOURCES
from nlsearch.ir import BookingSearch, PropertySearch
from nlsearch.tools import SEARCH_BOOKINGS, SEARCH_PROPERTIES, TOOLS

pytestmark = pytest.mark.django_db


@pytest.mark.parametrize(("resource", "filterset"), [(PROPERTIES, PropertyFilter), (BOOKINGS, BookingFilter)])
def test_contract_params_match_filterset(resource, filterset):
    assert resource.param_names == set(filterset.base_filters)


def test_contract_paths_match_the_url_routing():
    assert PROPERTIES.path == reverse("property-list")
    assert BOOKINGS.path == reverse("booking-list")


def test_contract_has_enough_filters_on_two_resources():
    assert len(RESOURCES) >= 2
    assert all(len(r.params) >= 6 for r in RESOURCES.values())


def test_enums_come_from_the_models():
    assert set(PROPERTIES.param("property_type").choices) == set(PropertyType.values)
    assert set(PROPERTIES.param("amenities").choices) == set(AmenityCode.values)
    assert set(BOOKINGS.param("status").choices) == set(BookingStatus.values)
    assert set(PROPERTIES.param("ordering").choices) == set(PROPERTY_ORDERING)
    assert set(BOOKINGS.param("ordering").choices) == set(BOOKING_ORDERING)


def test_tool_enums_match_contract():
    props = SEARCH_PROPERTIES["input_schema"]["properties"]
    assert set(props["amenities"]["items"]["enum"]) == set(AmenityCode.values)
    assert set(props["property_types"]["items"]["enum"]) == set(PropertyType.values)
    assert set(SEARCH_BOOKINGS["input_schema"]["properties"]["statuses"]["items"]["enum"]) == set(BookingStatus.values)


@pytest.mark.parametrize(("tool", "model"), [(SEARCH_PROPERTIES, PropertySearch), (SEARCH_BOOKINGS, BookingSearch)])
def test_every_tool_field_is_parsed_into_the_ir(tool, model):
    assert set(tool["input_schema"]["properties"]) == set(model.model_fields)


def _walk(schema, path="$"):
    yield path, schema
    for key, sub in schema.get("properties", {}).items():
        yield from _walk(sub, f"{path}.{key}")
    if "items" in schema:
        yield from _walk(schema["items"], f"{path}[]")


@pytest.mark.parametrize("tool", TOOLS, ids=lambda t: t["name"])
def test_tool_schemas_are_well_formed(tool):
    for path, node in _walk(tool["input_schema"]):
        assert not {"minimum", "maximum", "minLength", "maxLength", "multipleOf"} & set(node), path
        if node.get("type") == "object":
            assert node["additionalProperties"] is False, path
            assert set(node["required"]) <= set(node["properties"]), path
