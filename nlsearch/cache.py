from __future__ import annotations

import copy
import hashlib
import re
import unicodedata
from dataclasses import dataclass
from datetime import date

from django.core.cache import cache

from .constants import ALIASES, CACHE_TTL_S, NUM_RE, SLOT_RE
from .contract import known_cities
from .prompts import PROMPT_VERSION


@dataclass(frozen=True)
class Entity:
    """A city or a number found in the query text."""

    kind: str  # "CITY" | "NUM"
    index: int
    raw: str
    value: str | float

    @property
    def slot(self) -> str:
        return f"{self.kind}_{self.index}"

    @property
    def placeholder(self) -> str:
        return f"{{{{{self.slot}}}}}"


def normalize_query(query: str) -> str:
    """Lowercase, collapse whitespace and trim trailing punctuation.

    Args:
        query: The user's free text.

    Returns:
        The text in the form used for cache keys.
    """
    text = unicodedata.normalize("NFKC", query).lower()
    return " ".join(text.split()).strip(" .!?…")


def _key(kind: str, text: str, namespace: str, day: date | None = None) -> str:
    raw = f"{PROMPT_VERSION}|{namespace}|{kind}|{day.isoformat() if day else '-'}|{text}"
    return "nl:tr:" + hashlib.sha256(raw.encode()).hexdigest()


def get_exact(text: str, namespace: str, today: date) -> dict | None:
    """Look up a translation cached for exactly this text.

    Args:
        text: Normalized query text.
        namespace: Translator or model name.
        today: Reference date (for date-dependent entries).

    Returns:
        The cached payload, or ``None``.
    """
    return cache.get(_key("exact", text, namespace)) or cache.get(_key("exact", text, namespace, today))


def set_exact(text: str, namespace: str, today: date, payload: dict, date_dependent: bool) -> None:
    """Cache a translation for exactly this text.

    Args:
        text: Normalized query text.
        namespace: Translator or model name.
        today: Reference date; part of the key if ``date_dependent``.
        payload: The translation, usage and raw tool calls.
        date_dependent: Whether the translation holds resolved dates.
    """
    cache.set(_key("exact", text, namespace, today if date_dependent else None), payload, CACHE_TTL_S)


def get_pattern(template_text: str, namespace: str) -> dict | None:
    """Look up a translation template cached for a masked query.

    Args:
        template_text: Output of ``mask``.
        namespace: Translator or model name.

    Returns:
        The cached payload holding a template, or ``None``.
    """
    return cache.get(_key("pattern", template_text, namespace))


def set_pattern(template_text: str, namespace: str, payload: dict) -> None:
    """Cache a translation template for a masked query.

    Args:
        template_text: Output of ``mask``.
        namespace: Translator or model name.
        payload: Like the exact payload, with a template translation.
    """
    cache.set(_key("pattern", template_text, namespace), payload, CACHE_TTL_S)


def _city_vocabulary() -> list[tuple[str, str]]:
    """Return ``(spelling, canonical city)`` pairs, longest first."""
    cities = known_cities()
    vocab = [(c.lower(), c) for c in cities] + [(a, c) for a, c in ALIASES.items() if c in cities]
    return sorted(vocab, key=lambda pair: -len(pair[0]))


def mask(normalized: str) -> tuple[str, list[Entity]]:
    """Replace cities and numbers with numbered slots.

    Args:
        normalized: Output of ``normalize_query``.

    Returns:
        The template text and the entities in slot order.
    """
    entities: list[Entity] = []
    text = normalized
    for raw, canonical in _city_vocabulary():
        pattern = re.compile(rf"(?<!\w){re.escape(raw)}(?!\w)")
        if pattern.search(text):
            entity = Entity("CITY", sum(e.kind == "CITY" for e in entities), raw, canonical)
            entities.append(entity)
            text = pattern.sub(f"<{entity.slot}>", text)

    def to_slot(match: re.Match) -> str:
        raw = match.group(1)
        entity = Entity("NUM", sum(e.kind == "NUM" for e in entities), raw, float(raw.replace(",", ".")))
        entities.append(entity)
        return f"<{entity.slot}>"

    return NUM_RE.sub(to_slot, text), entities


def templatize(translation_json: dict, entities: list[Entity]) -> dict | None:
    """Swap entity values in a translation for their slots.

    Args:
        translation_json: ``Translation.to_json()`` output.
        entities: Entities from ``mask``.

    Returns:
        The template, or ``None`` if some entity was not used or two
        numbers are equal (the mapping would be ambiguous).
    """
    numbers = [e for e in entities if e.kind == "NUM"]
    if len({e.value for e in numbers}) != len(numbers):
        return None  # "2 bedrooms for 2 guests": which 2 went where?
    used: set[str] = set()

    def swap_in_text(text: str) -> str:
        for e in entities:
            tokens = {e.value, e.raw} if e.kind == "CITY" else {e.raw}
            for token in tokens:
                lookaround = (r"(?<!\w)", r"(?!\w)") if e.kind == "CITY" else (r"(?<![\d.])", r"(?![\d.])")
                new = re.sub(
                    f"{lookaround[0]}{re.escape(str(token))}{lookaround[1]}", e.placeholder, text, flags=re.IGNORECASE
                )
                if new != text:
                    used.add(e.slot)
                    text = new
        return text

    def walk(node):
        if isinstance(node, dict):
            return {k: walk(v) for k, v in node.items()}
        if isinstance(node, list):
            return [walk(v) for v in node]
        if isinstance(node, bool) or node is None:
            return node
        if isinstance(node, int | float):
            for e in numbers:
                if float(node) == e.value:
                    used.add(e.slot)
                    return e.placeholder
            return node
        if isinstance(node, str):
            return swap_in_text(node)
        return node

    template = walk(copy.deepcopy(translation_json))
    if used != {e.slot for e in entities}:
        return None  # e.g. "2k": the entity is not replayable
    return template


def realize(template: dict, entities: list[Entity]) -> dict | None:
    """Fill a template with this query's entities.

    Args:
        template: Output of ``templatize``.
        entities: Entities of the new query, from ``mask``.

    Returns:
        The translation, or ``None`` if a slot has no entity.
    """
    by_slot = {e.slot: e for e in entities}

    def fill(node):
        if isinstance(node, dict):
            return {k: fill(v) for k, v in node.items()}
        if isinstance(node, list):
            return [fill(v) for v in node]
        if not isinstance(node, str):
            return node
        whole = SLOT_RE.fullmatch(node)
        if whole and whole.group(2) == "NUM":
            value = by_slot[whole.group(1)].value
            return int(value) if float(value).is_integer() else value

        def substitute(match: re.Match) -> str:
            entity = by_slot[match.group(1)]
            return str(entity.value if entity.kind == "CITY" else entity.raw)

        return SLOT_RE.sub(substitute, node)

    try:
        return fill(template)
    except KeyError:
        return None
