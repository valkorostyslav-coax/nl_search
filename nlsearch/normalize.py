from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta

from listings.models import Property

from .cities import match_city
from .clarify import Clarification, NeedsClarification, number_options, option, patch
from .constants import (
    BOOKING_SORT,
    FIELD_GROUP,
    FLEXIBLE_WINDOW_NIGHTS,
    NEAR_ME_CITY_OPTIONS,
    NEAR_ME_RADIUS_KM,
    PROPERTY_SORT,
)
from .contract import known_cities
from .dates import Window, fmt_range, resolve
from .exceptions import DateResolutionError
from .ir import BookingSearch, PropertySearch, SearchCall


@dataclass
class Context:
    today: date
    location: tuple[float, float] | None = None
    search_index: int = 0


@dataclass
class Normalized:
    params: dict[str, object]
    origins: dict[str, str] = field(default_factory=dict)  # chip group -> query fragment
    derivations: dict[str, str] = field(default_factory=dict)  # chip group -> how computed
    notes: list[dict] = field(default_factory=list)  # chips that are not API filters
    assumptions: list[str] = field(default_factory=list)


def _origins(args: PropertySearch | BookingSearch) -> dict[str, str]:
    out: dict[str, str] = {}
    for ev in args.evidence:
        group = FIELD_GROUP.get(ev.field)
        if group and ev.text and ev.text not in out.get(group, ""):
            out[group] = f"{out[group]}, {ev.text}" if group in out else ev.text
    return out


def price_band(level: str, city: str | None, property_types: list[str]) -> tuple[int | None, int | None, str]:
    """Translate a price word into a range from the actual prices.

    Args:
        level: ``budget``, ``mid_range`` or ``premium``.
        city: Canonical city, or ``None`` for all cities.
        property_types: Narrow the sample to these types, if any exist.

    Returns:
        ``(min_price, max_price, explanation)``; a bound may be ``None``.
    """
    qs = Property.objects.filter(city__iexact=city) if city else Property.objects.all()
    typed = qs.filter(property_type__in=property_types) if property_types else qs
    if not typed.exists():  # e.g. no villas in that city: compare with the whole city
        property_types, typed = [], qs
    prices = sorted(typed.values_list("price_per_night", flat=True))
    if not prices:
        return None, None, "no matching listings to compare prices"

    def pct(p: float) -> int:
        return int(round(prices[min(len(prices) - 1, int(p * len(prices)))] / 50) * 50)

    scope = f"{', '.join(property_types) or 'places'} in {city or 'all cities'}"
    bands: dict[str, tuple[int | None, int | None, str]] = {
        "budget": (None, pct(0.33), f"cheapest third of {scope}"),
        "mid_range": (pct(0.33), pct(0.70), f"middle of the price range for {scope}"),
        "premium": (pct(0.75), None, f"top quarter of prices for {scope}"),
    }
    return bands.get(level, (None, None, f"unknown price level {level!r}"))


def _stay_window(win: Window, ctx: Context, n: Normalized) -> None:
    """Set available_from/available_to (to = check-out) if filterable."""
    start, end = win.start, win.end
    if end is not None and end < ctx.today:
        n.assumptions.append(f"{win.label} is in the past: availability is not filtered.")
        return
    if start is None or end is None:
        n.notes.append({"group": "dates", "label": "Dates", "value": f"{win.label} (flexible)"})
        n.assumptions.append("Open-ended dates: availability is not filtered.")
        return
    if start < ctx.today:
        start = ctx.today
        n.assumptions.append("Dates start today (the earlier part of the period has passed).")
    checkout = end if end > start else start + timedelta(days=1)
    if not win.explicit and win.start == win.end:
        n.assumptions.append("Assumed a 1-night stay.")
    nights = (checkout - start).days
    if nights > FLEXIBLE_WINDOW_NIGHTS:
        n.notes.append({"group": "dates", "label": "Dates", "value": f"{win.label} (flexible)"})
        n.assumptions.append(
            f"'{win.label}' is longer than {FLEXIBLE_WINDOW_NIGHTS} nights, so availability is not filtered. "
            "Pick exact dates to check availability."
        )
        return
    n.params["available_from"] = start.isoformat()
    n.params["available_to"] = checkout.isoformat()


def _near_me(a: PropertySearch, ctx: Context, n: Normalized) -> None:
    if ctx.location is None:
        cities = known_cities()[:NEAR_ME_CITY_OPTIONS]
        locate = option("📍 Use my current location", {"type": "use_location", "search": ctx.search_index})
        raise NeedsClarification(
            Clarification(
                kind="missing_location",
                question="“Near me” needs your location. Share it, or pick a city:",
                options=number_options([locate] + [patch(c, ctx.search_index, near_me=False, city=c) for c in cities]),
            )
        )
    radius = a.radius_km or NEAR_ME_RADIUS_KM
    n.params.update(lat=round(ctx.location[0], 5), lng=round(ctx.location[1], 5), radius_km=radius)
    if not a.radius_km:
        n.derivations["location"] = f"'near me' = within {radius:g} km"
    if "city" in n.params:
        n.assumptions.append("Both a city and 'near me' were given: results must match both.")


def normalize_properties(a: PropertySearch, ctx: Context) -> Normalized:
    n = Normalized(params={}, origins=_origins(a))
    p = n.params

    city_for_stats = None
    if a.city:
        p["city"] = a.city.strip()
        city_for_stats = match_city(a.city).city
    types = list(dict.fromkeys(t.lower() for t in a.property_types))
    if types:
        p["property_type"] = ",".join(types)

    if a.dates is not None:
        try:
            _stay_window(resolve(a.dates, ctx.today, for_stay=True), ctx, n)
        except DateResolutionError as exc:
            n.assumptions.append(f"Ignored dates: {exc}")

    if a.price_min is not None:
        p["min_price"] = round(a.price_min)
    if a.price_max is not None:
        p["max_price"] = round(a.price_max)
    if a.price_level:
        if "min_price" in p or "max_price" in p:
            n.assumptions.append(f"Used the explicit price and ignored the word for '{a.price_level}'.")
        else:
            lo, hi, how = price_band(a.price_level, city_for_stats, types)
            if lo is not None:
                p["min_price"] = lo
            if hi is not None:
                p["max_price"] = hi
            n.derivations["price"] = f"'{n.origins.get('price', a.price_level)}' = {how}"

    if a.bedrooms_min is not None:
        p["min_bedrooms"] = a.bedrooms_min
    if a.bedrooms_max is not None:
        p["max_bedrooms"] = a.bedrooms_max
    if a.guests is not None:
        p["guests"] = a.guests
    amenities = list(dict.fromkeys(x.lower() for x in a.amenities))
    if amenities:
        p["amenities"] = ",".join(amenities)
    if a.min_rating is not None:
        p["min_rating"] = a.min_rating
    if a.instant_book is not None:
        p["instant_book"] = a.instant_book

    if a.near_me:
        _near_me(a, ctx, n)
    elif a.radius_km:
        n.assumptions.append("A distance was given without a reference point; ignored.")

    if a.sort == "distance" and "lat" not in p:
        n.assumptions.append("Sorting by distance needs your location; ignored.")
    elif a.sort:
        p["ordering"] = PROPERTY_SORT.get(a.sort, a.sort)  # unknown: reported by the validator
    return n


def normalize_bookings(a: BookingSearch, ctx: Context) -> Normalized:
    n = Normalized(params={}, origins=_origins(a))
    p = n.params
    statuses = list(dict.fromkeys(s.lower() for s in a.statuses))
    if statuses:
        p["status"] = ",".join(statuses)
    if a.dates is not None:
        try:
            win = resolve(a.dates, ctx.today, for_stay=False)
        except DateResolutionError as exc:
            n.assumptions.append(f"Ignored dates: {exc}")
        else:
            if win.start:
                p["check_in_from"] = win.start.isoformat()
            if win.end:
                p["check_in_to"] = win.end.isoformat()
            if not win.explicit:
                said = n.origins.get("dates", a.dates.preset or "dates")
                n.derivations["dates"] = f"'{said}' = {fmt_range(win.start, win.end, ctx.today)}"
    if a.city:
        p["city"] = a.city.strip()
    types = list(dict.fromkeys(t.lower() for t in a.property_types))
    if types:
        p["property_type"] = ",".join(types)
    if a.total_min is not None:
        p["min_total"] = round(a.total_min)
    if a.total_max is not None:
        p["max_total"] = round(a.total_max)
    if a.guests_min is not None:
        p["min_guests"] = a.guests_min
    if a.guest_name:
        p["guest_name"] = a.guest_name.strip()
    if a.sort:
        p["ordering"] = BOOKING_SORT.get(a.sort, a.sort)
    return n


def normalize(call: SearchCall, ctx: Context) -> Normalized:
    """Turn one search call into API params plus chip metadata.

    Args:
        call: Resource and its IR arguments.
        ctx: Today, browser location and the search's index.

    Returns:
        Unvalidated params with origins, derivations, notes, assumptions.

    Raises:
        NeedsClarification: "Near me" without a browser location.
    """
    if isinstance(call.args, PropertySearch):
        return normalize_properties(call.args, ctx)
    return normalize_bookings(call.args, ctx)
