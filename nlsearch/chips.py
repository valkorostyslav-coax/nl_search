from __future__ import annotations

from collections.abc import Callable
from datetime import date

from django.db.models import TextChoices

from listings.choices import AmenityCode, BookingStatus, PropertyType

from .constants import GROUP_LABELS, ORDER_LABELS
from .contract import RESOURCES
from .dates import fmt_range


def money(value: object) -> str:
    return f"₴{int(float(str(value))):,}".replace(",", " ")


def _range(lo: object, hi: object, fmt: Callable[[object], str] = str, unit: str = "") -> str:
    if lo is not None and hi is not None:
        return f"{fmt(lo)}{unit}" if lo == hi else f"{fmt(lo)} – {fmt(hi)}{unit}"
    if lo is not None:
        return f"≥ {fmt(lo)}{unit}"
    return f"≤ {fmt(hi)}{unit}"


def _labels(csv: object, enum: type[TextChoices]) -> str:
    return ", ".join(enum(v).label if v in enum.values else v for v in str(csv).split(","))


def _date(value: object) -> date | None:
    return date.fromisoformat(str(value)) if value else None


def _display(group: str, p: dict, today: date) -> str:
    if group == "city":
        return str(p["city"])
    if group == "type":
        return _labels(p["property_type"], PropertyType)
    if group == "price":
        return _range(p.get("min_price"), p.get("max_price"), money)
    if group == "total":
        return _range(p.get("min_total"), p.get("max_total"), money)
    if group == "bedrooms":
        return _range(p.get("min_bedrooms"), p.get("max_bedrooms"), unit=" bd")
    if group == "guests":
        return f"{p.get('guests') or p.get('min_guests')}+ guests"
    if group == "amenities":
        return _labels(p["amenities"], AmenityCode)
    if group == "rating":
        return f"★ {float(p['min_rating']):g}+"
    if group == "instant_book":
        return "Instant book" if p["instant_book"] else "Request to book"
    if group == "location":
        return f"Within {float(p['radius_km']):g} km of you"
    if group == "dates":
        if "available_from" in p:
            start, end = _date(p["available_from"]), _date(p["available_to"])
            nights = (end - start).days if start and end else 0
            return f"{fmt_range(start, end, today)} · {nights} night{'s' if nights != 1 else ''}"
        return f"Check-in {fmt_range(_date(p.get('check_in_from')), _date(p.get('check_in_to')), today)}"
    if group == "ordering":
        return ORDER_LABELS.get(str(p["ordering"]), str(p["ordering"]))
    if group == "status":
        return _labels(p["status"], BookingStatus)
    if group == "guest_name":
        return f"“{p['guest_name']}”"
    return ", ".join(str(v) for v in p.values())


def build_chips(
    resource_name: str, params: dict, origins: dict, derivations: dict, notes: list[dict], today: date
) -> list[dict]:
    """Group validated params into chips with their provenance.

    Args:
        resource_name: Resource the params belong to.
        params: Validated API params.
        origins: Chip group -> query fragment it came from.
        derivations: Chip group -> how its value was computed.
        notes: Extra chips that are not API filters (flexible dates).
        today: Reference date for date labels.

    Returns:
        Chip dicts in contract order, notes last.
    """
    groups: dict[str, dict] = {}
    for prm in RESOURCES[resource_name].params:
        if prm.name in params:
            groups.setdefault(prm.group, {})[prm.name] = params[prm.name]

    chips = [
        {
            "group": group,
            "label": GROUP_LABELS.get(group, group),
            "value": _display(group, group_params, today),
            "params": group_params,
            "origin": origins.get(group),
            "derived": derivations.get(group),
            "kind": "filter",
        }
        for group, group_params in groups.items()
    ]
    chips += [
        {**note, "params": {}, "origin": origins.get(note["group"]), "derived": None, "kind": "note"} for note in notes
    ]
    return chips
