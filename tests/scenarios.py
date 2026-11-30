from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date, timedelta

from nlsearch.cache import normalize_query

Calls = list[dict]


def _meta(kw: dict) -> dict:
    return {
        "interpretation": kw.pop("interpretation", ""),
        "confidence": kw.pop("confidence", 0.92),
        "alternative_reading": kw.pop("alternative_reading", False),
        "unmapped_terms": kw.pop("unmapped_terms", []),
        "evidence": [{"field": f, "text": t} for f, t in kw.pop("evidence", {}).items()],
    }


def P(**kw) -> dict:
    meta = _meta(kw)
    return {"name": "search_properties", "input": {**kw, **meta}}


def B(**kw) -> dict:
    meta = _meta(kw)
    return {"name": "search_bookings", "input": {**kw, **meta}}


def ASK(question: str, options: list[str], reason: str = "contradiction") -> dict:
    return {"name": "ask_clarification", "input": {"reason": reason, "question": question, "options": options}}


def NO(reason: str, explanation: str, suggested: str = "none") -> dict:
    return {
        "name": "cannot_translate",
        "input": {"reason": reason, "explanation": explanation, "suggested_resource": suggested},
    }


def _next_occurrence(today: date, month: int, day: int) -> date:
    d = date(today.year, month, day)
    return d if d >= today else date(today.year + 1, month, day)


@dataclass
class Scenario:
    id: str
    query: str
    calls: Calls | Callable[[date], Calls]
    expect: dict
    followups: dict[str, Calls] = field(default_factory=dict)

    def calls_for(self, today: date) -> Calls:
        return self.calls(today) if callable(self.calls) else self.calls


SCENARIOS: list[Scenario] = [
    Scenario(
        "easy_two_bedroom",
        "2-bedroom apartments in Lviv under 2500 per night",
        [
            P(
                city="Lviv",
                property_types=["apartment"],
                bedrooms_min=2,
                bedrooms_max=2,
                price_max=2500,
                interpretation="2-bedroom apartments in Lviv up to ₴2500/night",
                confidence=0.96,
                evidence={
                    "city": "Lviv",
                    "property_types": "apartments",
                    "bedrooms_min": "2-bedroom",
                    "price_max": "under 2500 per night",
                },
            )
        ],
        {
            "status": "ok",
            "searches": [
                {
                    "resource": "properties",
                    "params": {
                        "city": "Lviv",
                        "property_type": "apartment",
                        "min_bedrooms": 2,
                        "max_bedrooms": 2,
                        "max_price": 2500,
                    },
                }
            ],
        },
    ),
    Scenario(
        "easy_bookings",
        "confirmed bookings in Kyiv",
        [
            B(
                statuses=["confirmed"],
                city="Kyiv",
                interpretation="Confirmed bookings in Kyiv",
                confidence=0.97,
                evidence={"statuses": "confirmed", "city": "Kyiv"},
            )
        ],
        {"status": "ok", "searches": [{"resource": "bookings", "params": {"status": "confirmed", "city": "Kyiv"}}]},
    ),
    Scenario(
        "easy_villa_sorted",
        "villas with a pool and sea view in Odesa, best rated first",
        [
            P(
                city="Odesa",
                property_types=["villa"],
                amenities=["pool", "sea_view"],
                sort="rating",
                interpretation="Villas in Odesa with a pool and sea view, highest rated first",
                evidence={
                    "property_types": "villas",
                    "amenities": "pool and sea view",
                    "city": "Odesa",
                    "sort": "best rated first",
                },
            )
        ],
        {
            "status": "ok",
            "searches": [
                {
                    "resource": "properties",
                    "params": {
                        "city": "Odesa",
                        "property_type": "villa",
                        "amenities": "pool,sea_view",
                        "ordering": "-rating",
                    },
                }
            ],
        },
    ),
    Scenario(
        "fuzzy_cheap_weekend",
        "cheap place in Lviv this weekend for 2 people",
        [
            P(
                city="Lviv",
                price_level="budget",
                dates={"preset": "this_weekend"},
                guests=2,
                interpretation="Budget places in Lviv this weekend for 2 guests",
                confidence=0.9,
                evidence={"price_level": "cheap", "city": "Lviv", "dates": "this weekend", "guests": "for 2 people"},
            )
        ],
        {
            "status": "ok",
            "searches": [
                {
                    "resource": "properties",
                    "params": {"city": "Lviv", "guests": 2},
                    "has_params": ["max_price", "available_from", "available_to"],
                }
            ],
        },
    ),
    Scenario(
        "fuzzy_near_me",
        "pet-friendly cabin near me with a sauna",
        [
            P(
                property_types=["cabin"],
                amenities=["pets_allowed", "sauna"],
                near_me=True,
                interpretation="Pet-friendly cabins with a sauna near you",
                evidence={"amenities": "pet-friendly, sauna", "property_types": "cabin", "near_me": "near me"},
            )
        ],
        {"status": "needs_clarification", "clarification": "missing_location"},
    ),
    Scenario(
        "fuzzy_last_quarter",
        "cancelled bookings from last quarter over 10k",
        [
            B(
                statuses=["cancelled"],
                dates={"preset": "last_quarter"},
                total_min=10000,
                interpretation="Cancelled bookings with check-in last quarter, total over ₴10,000",
                evidence={"statuses": "cancelled", "dates": "last quarter", "total_min": "over 10k"},
            )
        ],
        {
            "status": "ok",
            "searches": [
                {
                    "resource": "bookings",
                    "params": {"status": "cancelled", "min_total": 10000},
                    "has_params": ["check_in_from", "check_in_to"],
                }
            ],
        },
    ),
    Scenario(
        "fuzzy_family_next_month",
        "something nice and highly rated in Bukovel for a family of 5 next month",
        [
            P(
                city="Bukovel",
                min_rating=4.5,
                guests=5,
                dates={"preset": "next_month"},
                interpretation="Highly rated places in Bukovel for 5 guests next month",
                confidence=0.85,
                evidence={
                    "min_rating": "highly rated",
                    "city": "Bukovel",
                    "guests": "family of 5",
                    "dates": "next month",
                },
            )
        ],
        {
            "status": "ok",
            "searches": [
                {
                    "resource": "properties",
                    "params": {"city": "Bukovel", "min_rating": 4.5, "guests": 5},
                    "lacks_params": ["available_from"],
                }
            ],
        },
    ),
    Scenario(
        "fuzzy_shorthand",
        "under 2k a night in Kyiv with a workspace and fast wifi",
        [
            P(
                city="Kyiv",
                price_max=2000,
                amenities=["workspace", "wifi"],
                unmapped_terms=["fast"],
                interpretation="Places in Kyiv up to ₴2000/night with a workspace and Wi-Fi",
                confidence=0.88,
                evidence={"price_max": "under 2k a night", "city": "Kyiv", "amenities": "workspace and fast wifi"},
            )
        ],
        {
            "status": "ok",
            "searches": [
                {"resource": "properties", "params": {"city": "Kyiv", "max_price": 2000, "amenities": "workspace,wifi"}}
            ],
        },
    ),
    Scenario(
        "ambiguous_resource",
        "Lviv in December",
        [
            P(
                city="Lviv",
                dates={"month": 12},
                alternative_reading=True,
                confidence=0.6,
                interpretation="Places to stay in Lviv in December",
                evidence={"city": "Lviv", "dates": "December"},
            ),
            B(
                city="Lviv",
                dates={"month": 12},
                alternative_reading=True,
                confidence=0.6,
                interpretation="Bookings in Lviv with check-in in December",
                evidence={"city": "Lviv", "dates": "December"},
            ),
        ],
        {"status": "needs_clarification", "clarification": "ambiguous_resource"},
    ),
    Scenario(
        "contradiction_words",
        "cheap luxury villa in Bukovel",
        [ASK("Do you want budget villas or premium villas in Bukovel?", ["Budget villas", "Premium villas"])],
        {"status": "needs_clarification", "clarification": "model_contradiction"},
        followups={
            "budget villas": [
                P(
                    city="Bukovel",
                    property_types=["villa"],
                    price_level="budget",
                    interpretation="Budget villas in Bukovel",
                    evidence={"price_level": "Budget"},
                )
            ],
            "premium villas": [
                P(
                    city="Bukovel",
                    property_types=["villa"],
                    price_level="premium",
                    interpretation="Premium villas in Bukovel",
                    evidence={"price_level": "Premium"},
                )
            ],
        },
    ),
    Scenario(
        "contradiction_numbers",
        "apartments in Kyiv between 3000 and 1500",
        [
            P(
                city="Kyiv",
                property_types=["apartment"],
                price_min=3000,
                price_max=1500,
                interpretation="Apartments in Kyiv priced between 3000 and 1500",
                confidence=0.7,
                evidence={"city": "Kyiv", "property_types": "apartments", "price_min": "3000", "price_max": "1500"},
            )
        ],
        {"status": "needs_clarification", "clarification": "contradiction"},
    ),
    Scenario(
        "typo_city",
        "studio in Lvov with kitchen",
        [
            P(
                city="Lvov",
                property_types=["studio"],
                amenities=["kitchen"],
                interpretation="Studios in Lviv with a kitchen",
                evidence={"city": "Lvov", "property_types": "studio", "amenities": "kitchen"},
            )
        ],
        {
            "status": "ok",
            "searches": [
                {
                    "resource": "properties",
                    "params": {"city": "Lviv", "property_type": "studio"},
                    "issues": ["city_corrected"],
                }
            ],
        },
    ),
    Scenario(
        "unknown_city",
        "beach house in Springfield",
        [
            P(
                city="Springfield",
                property_types=["house"],
                unmapped_terms=["beach"],
                confidence=0.8,
                interpretation="Houses near the beach in Springfield",
                evidence={"city": "Springfield", "property_types": "house"},
            )
        ],
        {"status": "needs_clarification", "clarification": "unknown_city"},
    ),
    Scenario(
        "out_of_scope",
        "what's the weather in Odesa tomorrow?",
        [NO("out_of_scope", "I can only search places to stay and bookings, not the weather.")],
        {"status": "fallback", "fallback": "out_of_scope"},
    ),
    Scenario(
        "action_request",
        "cancel my booking for Friday",
        [
            NO(
                "out_of_scope",
                "Search can't cancel bookings, but it can find them. Use the bookings filters.",
                "bookings",
            )
        ],
        {"status": "fallback", "fallback": "out_of_scope"},
    ),
    Scenario(
        "too_vague",
        "a place that feels like home",
        [P(unmapped_terms=["feels like home"], confidence=0.3, interpretation="Any place to stay")],
        {"status": "fallback", "fallback": "low_confidence"},
    ),
    Scenario(
        "unmapped_partial",
        "apartments with a jacuzzi in Kyiv",
        [
            P(
                city="Kyiv",
                property_types=["apartment"],
                unmapped_terms=["jacuzzi"],
                confidence=0.8,
                interpretation="Apartments in Kyiv (jacuzzi is not a searchable amenity)",
                evidence={"property_types": "apartments", "city": "Kyiv"},
            )
        ],
        {
            "status": "ok",
            "searches": [{"resource": "properties", "params": {"city": "Kyiv", "property_type": "apartment"}}],
        },
    ),
    # --- multi-intent, multilingual
    Scenario(
        "multi_intent",
        "show upcoming bookings in Odesa and find a cheap studio there for next weekend",
        [
            B(
                statuses=["confirmed", "pending"],
                dates={"preset": "upcoming"},
                city="Odesa",
                interpretation="Upcoming bookings in Odesa",
                evidence={"dates": "upcoming", "city": "Odesa"},
            ),
            P(
                city="Odesa",
                property_types=["studio"],
                price_level="budget",
                dates={"preset": "next_weekend"},
                interpretation="Budget studios in Odesa next weekend",
                evidence={"price_level": "cheap", "property_types": "studio", "dates": "next weekend"},
            ),
        ],
        {
            "status": "ok",
            "searches": [
                {"resource": "bookings", "params": {"city": "Odesa", "status": "confirmed,pending"}},
                {"resource": "properties", "params": {"city": "Odesa", "property_type": "studio"}},
            ],
        },
    ),
    Scenario(
        "uk_weekend",
        "дешева квартира у Львові на ці вихідні",
        [
            P(
                city="Lviv",
                property_types=["apartment"],
                price_level="budget",
                dates={"preset": "this_weekend"},
                interpretation="Недорогі квартири у Львові на ці вихідні",
                evidence={
                    "price_level": "дешева",
                    "property_types": "квартира",
                    "city": "Львові",
                    "dates": "на ці вихідні",
                },
            )
        ],
        {
            "status": "ok",
            "searches": [
                {
                    "resource": "properties",
                    "params": {"city": "Lviv", "property_type": "apartment"},
                    "has_params": ["max_price", "available_from"],
                }
            ],
        },
    ),
    Scenario(
        "uk_bookings",
        "скасовані бронювання за минулий місяць",
        [
            B(
                statuses=["cancelled"],
                dates={"preset": "last_month"},
                interpretation="Скасовані бронювання із заїздом минулого місяця",
                evidence={"statuses": "скасовані", "dates": "за минулий місяць"},
            )
        ],
        {
            "status": "ok",
            "searches": [
                {
                    "resource": "bookings",
                    "params": {"status": "cancelled"},
                    "has_params": ["check_in_from", "check_in_to"],
                }
            ],
        },
    ),
    Scenario(
        "no_matches",
        "apartmnets in Kyiv with a pool",
        [
            P(
                city="Kyiv",
                property_types=["apartment"],
                amenities=["pool"],
                interpretation="Apartments in Kyiv with a pool",
                evidence={
                    "property_types": "apartmnets",
                    "city": "Kyiv",
                    "amenities": "pool",
                },
            )
        ],
        {
            "status": "ok",
            "searches": [
                {
                    "resource": "properties",
                    "params": {"city": "Kyiv", "property_type": "apartment", "amenities": "pool"},
                }
            ],
        },
    ),
    Scenario(
        "past_dates",
        "flats in Lviv available last weekend",
        lambda today: [
            P(
                city="Lviv",
                property_types=["apartment"],
                dates={
                    "start": (today - timedelta(days=today.weekday() + 3)).isoformat(),
                    "end": (today - timedelta(days=today.weekday() + 1)).isoformat(),
                },
                interpretation="Apartments in Lviv available last weekend",
                evidence={"city": "Lviv", "property_types": "flats", "dates": "last weekend"},
            )
        ],
        {
            "status": "ok",
            "searches": [{"resource": "properties", "params": {"city": "Lviv"}, "lacks_params": ["available_from"]}],
        },
    ),
    Scenario(
        "explicit_dates",
        "villa in Odesa from Dec 20 to Dec 23 for 6 guests",
        lambda today: [
            P(
                city="Odesa",
                property_types=["villa"],
                guests=6,
                dates={
                    "start": _next_occurrence(today, 12, 20).isoformat(),
                    "end": _next_occurrence(today, 12, 23).isoformat(),
                },
                interpretation="Villas in Odesa for 6 guests, 20–23 Dec",
                evidence={
                    "property_types": "villa",
                    "city": "Odesa",
                    "dates": "from Dec 20 to Dec 23",
                    "guests": "6 guests",
                },
            )
        ],
        {
            "status": "ok",
            "searches": [
                {
                    "resource": "properties",
                    "params": {"city": "Odesa", "guests": 6},
                    "has_params": ["available_from", "available_to"],
                }
            ],
        },
    ),
]


_BY_QUERY = {normalize_query(s.query): s for s in SCENARIOS}


def scripted_calls(query: str, followup: tuple[str, str] | None, today: date) -> Calls:
    """Return the tool calls the fake model answers ``query`` with."""
    scenario = _BY_QUERY.get(normalize_query(query))
    if scenario is None:
        return []
    if followup:
        return scenario.followups.get(normalize_query(followup[1]), [])
    return scenario.calls_for(today)


def check_expectation(scenario: Scenario, response: dict) -> list[str]:
    """Compare a pipeline response with ``scenario.expect``.

    Args:
        golden: The scenario.
        response: Output of ``pipeline.run``.

    Returns:
        Human-readable mismatches; empty when the response passes.
    """
    exp, problems = scenario.expect, []
    if response["status"] != exp["status"]:
        return [f"status {response['status']!r} != {exp['status']!r}"]
    if "clarification" in exp and response["clarification"]["kind"] != exp["clarification"]:
        problems.append(f"clarification {response['clarification']['kind']!r} != {exp['clarification']!r}")
    if "fallback" in exp and response["fallback"]["reason"] != exp["fallback"]:
        problems.append(f"fallback {response['fallback']['reason']!r} != {exp['fallback']!r}")
    for i, want in enumerate(exp.get("searches", [])):
        got_all = response.get("searches", [])
        if i >= len(got_all):
            problems.append(f"missing search #{i}")
            continue
        got = got_all[i]
        if got["resource"] != want["resource"]:
            problems.append(f"search #{i}: resource {got['resource']!r} != {want['resource']!r}")
        for k, v in want.get("params", {}).items():
            if str(got["params"].get(k)) != str(v):
                problems.append(f"search #{i}: {k}={got['params'].get(k)!r}, expected {v!r}")
        problems += [f"search #{i}: missing {k}" for k in want.get("has_params", []) if k not in got["params"]]
        problems += [f"search #{i}: unexpected {k}" for k in want.get("lacks_params", []) if k in got["params"]]
        codes = {x["code"] for x in got["issues"]}
        problems += [f"search #{i}: no issue {c}" for c in want.get("issues", []) if c not in codes]
    return problems
