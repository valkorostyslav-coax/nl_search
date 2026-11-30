from __future__ import annotations

import difflib
from dataclasses import dataclass, field

from .constants import ALIASES
from .contract import known_cities


@dataclass
class CityMatch:
    city: str | None
    how: str  # exact | alias | fuzzy | ambiguous | unknown
    candidates: list[str] = field(default_factory=list)


def match_city(raw: str, cities: list[str] | None = None) -> CityMatch:
    cities = cities if cities is not None else known_cities()
    value = " ".join(raw.strip().lower().split())
    by_lower = {c.lower(): c for c in cities}

    if value in by_lower:
        return CityMatch(by_lower[value], "exact")
    if value in ALIASES and ALIASES[value] in cities:
        return CityMatch(ALIASES[value], "alias")

    vocabulary = list(by_lower) + [a for a, c in ALIASES.items() if c in cities]
    close = difflib.get_close_matches(value, vocabulary, n=5, cutoff=0.75)
    canonical = list(dict.fromkeys(by_lower.get(c) or ALIASES[c] for c in close))
    if len(canonical) == 1:
        return CityMatch(canonical[0], "fuzzy")
    if len(canonical) > 1:
        return CityMatch(None, "ambiguous", canonical[:4])

    loose = difflib.get_close_matches(value, list(by_lower), n=3, cutoff=0.45)
    return CityMatch(None, "unknown", [by_lower[c] for c in loose])
