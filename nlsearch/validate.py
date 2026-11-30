from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta

from listings.constants import MAX_STAY_NIGHTS

from .cities import match_city
from .constants import BLOCKING, MAX_TEXT_CHARS, RANGE_PAIRS
from .contract import RESOURCES, Param


@dataclass
class Issue:
    code: str
    param: str
    message: str
    severity: str  # info | warning | error
    data: dict = field(default_factory=dict)

    def as_dict(self) -> dict:
        return {"code": self.code, "param": self.param, "message": self.message, "severity": self.severity}


@dataclass
class Report:
    params: dict[str, object]
    issues: list[Issue] = field(default_factory=list)

    @property
    def blocking(self) -> list[Issue]:
        return [i for i in self.issues if i.code in BLOCKING]


def _coerce_city(name: str, raw: object, issues: list[Issue]) -> str | None:
    m = match_city(str(raw))
    if m.city is None:
        message = f"No city called “{raw}” in the inventory."
        issues.append(Issue("unknown_city", name, message, "error", {"raw": str(raw), "candidates": m.candidates}))
    elif m.how in ("fuzzy", "alias") and m.city.lower() != str(raw).strip().lower():
        issues.append(Issue("city_corrected", name, f"Interpreted “{raw}” as {m.city}.", "info"))
    return m.city


def _coerce_enum(param: Param, raw: object, issues: list[Issue]) -> str | None:
    values = [v.strip() for v in str(raw).split(",") if v.strip()] if param.kind == "enum_list" else [str(raw)]
    good = [v for v in values if v in param.choices]
    bad = [v for v in values if v not in param.choices]
    if bad:
        message = f"Not supported by the API: {', '.join(bad)} (dropped)."
        issues.append(Issue("invalid_enum", param.name, message, "warning", {"dropped": bad}))
    if not good:
        return None
    return ",".join(good) if param.kind == "enum_list" else good[0]


def _coerce_number(param: Param, raw: object, issues: list[Issue]) -> float | int | None:
    try:
        value = float(str(raw))
    except ValueError:
        issues.append(Issue("invalid_number", param.name, f"“{raw}” is not a number (dropped).", "warning"))
        return None
    lo = param.min if param.min is not None else value
    hi = param.max if param.max is not None else value
    clamped = min(max(value, lo), hi)
    if clamped != value:
        message = f"{param.label} {value:g} is outside {lo:g}–{hi:g}; using {clamped:g}."
        issues.append(Issue("clamped", param.name, message, "warning"))
    return int(round(clamped)) if param.kind == "int" else round(clamped, 5)


def _coerce(param: Param, raw: object, issues: list[Issue]) -> object | None:
    if param.kind == "city":
        return _coerce_city(param.name, raw, issues)
    if param.kind in ("enum", "enum_list"):
        return _coerce_enum(param, raw, issues)
    if param.kind in ("int", "decimal"):
        return _coerce_number(param, raw, issues)
    if param.kind == "bool":
        return raw if isinstance(raw, bool) else str(raw).lower() in ("1", "true", "yes")
    if param.kind == "date":
        try:
            return date.fromisoformat(str(raw)).isoformat()
        except ValueError:
            issues.append(Issue("invalid_date", param.name, f"“{raw}” is not a date (dropped).", "warning"))
            return None
    return str(raw).strip()[:MAX_TEXT_CHARS] or None


def _check_stay(clean: dict, issues: list[Issue]) -> None:
    geo = [k for k in ("lat", "lng", "radius_km") if k in clean]
    if geo and len(geo) < 3:
        for k in geo:
            clean.pop(k)
        message = "Location filter needs lat, lng and radius (dropped)."
        issues.append(Issue("incomplete_geo", "radius_km", message, "warning"))
    if clean.get("ordering") == "distance" and "lat" not in clean:
        clean.pop("ordering")
        message = "Sorting by distance needs a location (dropped)."
        issues.append(Issue("ordering_needs_location", "ordering", message, "warning"))

    start, end = clean.get("available_from"), clean.get("available_to")
    if bool(start) != bool(end):
        clean.pop("available_from", None)
        clean.pop("available_to", None)
        message = "Both check-in and check-out are needed (dropped)."
        issues.append(Issue("incomplete_dates", "available_from", message, "warning"))
    elif start and end:
        d_start, d_end = date.fromisoformat(str(start)), date.fromisoformat(str(end))
        if d_end <= d_start:
            clean["available_to"] = (d_start + timedelta(days=1)).isoformat()
            message = "Check-out was not after check-in; using 1 night."
            issues.append(Issue("checkout_fixed", "available_to", message, "warning"))
        elif (d_end - d_start).days > MAX_STAY_NIGHTS:
            clean.pop("available_from")
            clean.pop("available_to")
            message = f"Stays are limited to {MAX_STAY_NIGHTS} nights (dates dropped)."
            issues.append(Issue("stay_too_long", "available_to", message, "warning"))


def validate(resource_name: str, params: dict[str, object]) -> Report:
    """Check params against the contract, fixing what can be fixed.

    Args:
        resource_name: ``"properties"`` or ``"bookings"``.
        params: Normalized params.

    Returns:
        Clean params and the issues found; ``Report.blocking`` lists the
        ones that need the user (contradiction, unknown city).
    """
    resource = RESOURCES[resource_name]
    issues: list[Issue] = []
    clean: dict[str, object] = {}

    for name, raw in params.items():
        if name not in resource.param_names:
            message = f"{name} is not a filter of {resource.path} (dropped)."
            issues.append(Issue("unknown_param", name, message, "warning"))
        elif raw is not None and raw != "":
            value = _coerce(resource.param(name), raw, issues)
            if value is not None:
                clean[name] = value

    for low, high in RANGE_PAIRS[resource_name]:
        lo, hi = clean.get(low), clean.get(high)
        if _is_inverted(lo, hi):
            message = f"{resource.param(low).label} ({lo}) is greater than {resource.param(high).label} ({hi})."
            issues.append(Issue("contradiction", high, message, "error", {"low": low, "high": high}))

    if resource_name == "properties":
        _check_stay(clean, issues)

    return Report(params=clean, issues=issues)


def _is_inverted(lo: object, hi: object) -> bool:
    if lo is None or hi is None:
        return False
    if isinstance(lo, str):  # ISO dates compare correctly as strings
        return lo > str(hi)
    return float(str(lo)) > float(str(hi))
