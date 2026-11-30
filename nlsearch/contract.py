from __future__ import annotations

from dataclasses import asdict, dataclass
from functools import partial
from typing import Literal

from django.core.cache import cache
from django_filters import FilterSet

from listings.filters import BookingFilter, PropertyFilter
from listings.models import Property

from .constants import CITIES_CACHE_KEY, CITIES_CACHE_TTL_S

ParamKind = Literal["city", "enum", "enum_list", "int", "decimal", "bool", "date", "text"]


@dataclass(frozen=True)
class Param:
    name: str
    kind: ParamKind
    label: str
    group: str  # params shown, edited and removed together as one chip
    choices: tuple[str, ...] = ()
    min: float | None = None
    max: float | None = None
    unit: str = ""
    hidden: bool = False  # not shown in the classic filter form


@dataclass(frozen=True)
class Resource:
    name: str
    path: str
    label: str
    params: tuple[Param, ...]

    def param(self, name: str) -> Param:
        return next(p for p in self.params if p.name == name)

    @property
    def param_names(self) -> set[str]:
        return {p.name for p in self.params}


def _param(filterset: type[FilterSet], name: str, kind: ParamKind, label: str, group: str, **kw) -> Param:
    extra = filterset.base_filters[name].extra
    return Param(
        name,
        kind,
        label,
        group,
        choices=tuple(value for value, _ in extra.get("choices", ())),
        min=extra.get("min_value"),
        max=extra.get("max_value"),
        **kw,
    )


_prop = partial(_param, PropertyFilter)
_book = partial(_param, BookingFilter)

PROPERTIES = Resource(
    "properties",
    "/api/properties/",
    "Places to stay",
    (
        _prop("city", "city", "City", "city"),
        _prop("property_type", "enum_list", "Type", "type"),
        _prop("min_price", "int", "Min price", "price", unit="₴/night"),
        _prop("max_price", "int", "Max price", "price", unit="₴/night"),
        _prop("min_bedrooms", "int", "Min bedrooms", "bedrooms"),
        _prop("max_bedrooms", "int", "Max bedrooms", "bedrooms"),
        _prop("guests", "int", "Guests", "guests"),
        _prop("amenities", "enum_list", "Amenities", "amenities"),
        _prop("min_rating", "decimal", "Min rating", "rating", unit="★"),
        _prop("instant_book", "bool", "Instant book", "instant_book"),
        _prop("lat", "decimal", "Latitude", "location", hidden=True),
        _prop("lng", "decimal", "Longitude", "location", hidden=True),
        _prop("radius_km", "decimal", "Radius", "location", unit="km"),
        _prop("available_from", "date", "Check-in", "dates"),
        _prop("available_to", "date", "Check-out", "dates"),
        _prop("ordering", "enum", "Sort", "ordering"),
    ),
)

BOOKINGS = Resource(
    "bookings",
    "/api/bookings/",
    "Bookings",
    (
        _book("status", "enum_list", "Status", "status"),
        _book("check_in_from", "date", "Check-in from", "dates"),
        _book("check_in_to", "date", "Check-in to", "dates"),
        _book("city", "city", "City", "city"),
        _book("property_type", "enum_list", "Type", "type"),
        _book("min_total", "int", "Min total", "total", unit="₴"),
        _book("max_total", "int", "Max total", "total", unit="₴"),
        _book("min_guests", "int", "Min guests", "guests"),
        _book("guest_name", "text", "Guest", "guest_name"),
        _book("property", "int", "Property ID", "property", hidden=True),
        _book("ordering", "enum", "Sort", "ordering"),
    ),
)

RESOURCES: dict[str, Resource] = {r.name: r for r in (PROPERTIES, BOOKINGS)}


def known_cities() -> list[str]:
    """Return the cities in the inventory (data-driven, not an enum)."""
    cities = cache.get(CITIES_CACHE_KEY)
    if cities is None:
        # order_by() drops Meta.ordering, else DISTINCT covers (city, id)
        cities = list(Property.objects.order_by("city").values_list("city", flat=True).distinct())
        cache.set(CITIES_CACHE_KEY, cities, CITIES_CACHE_TTL_S)
    return cities


def contract_as_json() -> dict:
    """Serialize the contract for the UI (filter form, chip editors)."""
    return {
        "cities": known_cities(),
        "resources": {
            name: {"path": r.path, "label": r.label, "params": [asdict(p) for p in r.params]}
            for name, r in RESOURCES.items()
        },
    }
