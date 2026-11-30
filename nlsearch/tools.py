from __future__ import annotations

from .contract import BOOKINGS, PROPERTIES

DATE_PRESETS = (
    "today",
    "tomorrow",
    "this_weekend",
    "next_weekend",
    "this_week",
    "next_week",
    "this_month",
    "next_month",
    "last_month",
    "this_quarter",
    "next_quarter",
    "last_quarter",
    "this_year",
    "last_year",
    "last_7_days",
    "last_30_days",
    "next_7_days",
    "next_30_days",
    "upcoming",
    "past",
)
PRICE_LEVELS = ("budget", "mid_range", "premium")
PROPERTY_SORTS = ("price_asc", "price_desc", "rating", "distance", "newest")
BOOKING_SORTS = ("check_in_asc", "check_in_desc", "total_desc", "total_asc", "newest")
CLARIFY_REASONS = ("contradiction", "ambiguous", "missing_info")
REJECT_REASONS = ("out_of_scope", "too_vague", "unsupported_filter")


def _obj(properties: dict, required: list[str] | None = None, description: str = "") -> dict:
    schema = {"type": "object", "properties": properties, "required": required or [], "additionalProperties": False}
    if description:
        schema["description"] = description
    return schema


def _enum(values, description: str = "") -> dict:
    return {"type": "string", "enum": list(values), **({"description": description} if description else {})}


def _arr(items: dict, description: str = "") -> dict:
    return {"type": "array", "items": items, **({"description": description} if description else {})}


def _num(description: str) -> dict:
    return {"type": "number", "description": description}


def _int(description: str) -> dict:
    return {"type": "integer", "description": description}


DATE_EXPR = _obj(
    {
        "preset": _enum(DATE_PRESETS, "Relative period. Prefer this over absolute dates whenever it fits."),
        "month": _int("Calendar month 1-12 for 'in December' style requests (no year unless the user says one)."),
        "year": _int("Only when the user explicitly states a year."),
        "start": {
            "type": "string",
            "format": "date",
            "description": "Explicit start date (YYYY-MM-DD) the user named.",
        },
        "end": {"type": "string", "format": "date", "description": "Explicit end date (YYYY-MM-DD) the user named."},
    },
    description="Use exactly one style: preset, month(+year), or start/end.",
)

META_PROPS = {
    "interpretation": {
        "type": "string",
        "description": "One short sentence: what you understood, in the user's language.",
    },
    "confidence": _num("0.0-1.0. How sure you are that these filters capture what the user meant."),
    "alternative_reading": {
        "type": "boolean",
        "description": "true if this call is one of several competing interpretations of an ambiguous query "
        "(e.g. 'Lviv in December' = find a stay OR list bookings). false if it is a distinct thing the user asked for.",
    },
    "unmapped_terms": _arr(
        {"type": "string"},
        "Words/phrases from the query with no matching filter (e.g. 'quiet', 'jacuzzi', "
        "'near the stadium'). Never drop them silently.",
    ),
    "evidence": _arr(
        _obj({"field": {"type": "string"}, "text": {"type": "string"}}, ["field", "text"]),
        "For each filled field: the exact query fragment it came from, e.g. {field: 'price_level', text: 'cheap'}.",
    ),
}
META_REQUIRED = list(META_PROPS)

SEARCH_PROPERTIES = {
    "name": "search_properties",
    "description": (
        "Find places to stay (apartments, houses, villas, rooms...) to rent. Use for anything about looking for "
        "accommodation, prices per night, availability for dates, amenities, location."
    ),
    "input_schema": _obj(
        {
            "city": {"type": "string", "description": "Canonical English city name, e.g. Kyiv, Lviv, Odesa."},
            "property_types": _arr(_enum(PROPERTIES.param("property_type").choices), "'flat' = apartment."),
            "price_min": _num("Lower bound, UAH per night, as stated."),
            "price_max": _num("Upper bound, UAH per night, as stated."),
            "price_level": _enum(
                PRICE_LEVELS,
                "Qualitative price words: cheap/budget/affordable -> budget; "
                "luxury/upscale/fancy -> premium. Do NOT invent numbers for these.",
            ),
            "bedrooms_min": _int("'2-bedroom' -> min=max=2; 'at least 2 bedrooms' -> min=2; studio -> 0."),
            "bedrooms_max": _int("Upper bedroom bound."),
            "guests": _int("Number of people that must fit. 'for a couple' -> 2, 'family of 5' -> 5."),
            "amenities": _arr(_enum(PROPERTIES.param("amenities").choices), "Required amenities (all must match)."),
            "min_rating": _num("0-5. 'highly rated'/'great reviews' -> 4.5, 'good reviews' -> 4.0."),
            "instant_book": {"type": "boolean", "description": "true for 'book instantly', 'no host approval'."},
            "near_me": {"type": "boolean", "description": "true for 'near me', 'nearby', 'around here', 'біля мене'."},
            "radius_km": _num("Only if the user gives a distance ('within 3 km'). Walking distance = 1.5."),
            "dates": DATE_EXPR,
            "sort": _enum(PROPERTY_SORTS, "Only when the user asks for an order ('cheapest first' -> price_asc)."),
            **META_PROPS,
        },
        META_REQUIRED,
    ),
}

SEARCH_BOOKINGS = {
    "name": "search_bookings",
    "description": (
        "List existing reservations/bookings (back-office view): by status, check-in period, city, guest, "
        "total price. Use when the user talks about bookings, reservations, stays that happened or are booked."
    ),
    "input_schema": _obj(
        {
            "statuses": _arr(_enum(BOOKINGS.param("status").choices), "'active'/'upcoming' -> confirmed+pending."),
            "dates": {**DATE_EXPR, "description": "Period that the CHECK-IN date falls into."},
            "city": {"type": "string", "description": "Canonical English city name."},
            "property_types": _arr(_enum(BOOKINGS.param("property_type").choices)),
            "total_min": _num("Lower bound of the booking total, as stated."),
            "total_max": _num("Upper bound of the booking total, as stated."),
            "guests_min": _int("Minimum party size."),
            "guest_name": {"type": "string", "description": "Guest name or surname fragment."},
            "sort": _enum(BOOKING_SORTS, "'most expensive' -> total_desc, 'latest/recent' -> check_in_desc."),
            **META_PROPS,
        },
        META_REQUIRED,
    ),
}

ASK_CLARIFICATION = {
    "name": "ask_clarification",
    "description": (
        "Ask ONE short question when the query is self-contradictory in words (e.g. 'cheap luxury villa') or "
        "critical information is missing and no reasonable default exists. Do not use it for ambiguity between "
        "resources (call both search tools with alternative_reading=true instead), for 'near me' (handled by the "
        "app), or for numeric ranges (copy numbers as stated; the app checks them)."
    ),
    "input_schema": _obj(
        {
            "reason": _enum(CLARIFY_REASONS),
            "question": {"type": "string", "description": "In the user's language."},
            "options": _arr({"type": "string"}, "2-4 short answers the user can click."),
        },
        ["reason", "question", "options"],
    ),
}
с
CANNOT_TRANSLATE = {
    "name": "cannot_translate",
    "description": (
        "Use when the request cannot be expressed with the available filters at all: off-topic questions "
        "(weather, chit-chat), requests to book/cancel/modify (this is search only), or queries too vague to "
        "yield a single filter."
    ),
    "input_schema": _obj(
        {
            "reason": _enum(REJECT_REASONS),
            "explanation": {"type": "string", "description": "One sentence for the user, in their language."},
            "suggested_resource": _enum(("properties", "bookings", "none")),
        },
        ["reason", "explanation", "suggested_resource"],
    ),
}

TOOLS: list[dict] = [SEARCH_PROPERTIES, SEARCH_BOOKINGS, ASK_CLARIFICATION, CANNOT_TRANSLATE]
