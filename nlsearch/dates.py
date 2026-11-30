from __future__ import annotations

import calendar
from dataclasses import dataclass
from datetime import date, timedelta

from .exceptions import DateResolutionError
from .ir import DateExpr


@dataclass(frozen=True)
class Window:
    start: date | None
    end: date | None
    label: str
    explicit: bool = False  # user named dates; for stays end = check-out


def _month_bounds(year: int, month: int) -> tuple[date, date]:
    return date(year, month, 1), date(year, month, calendar.monthrange(year, month)[1])


def _shift_month(year: int, month: int, delta: int) -> tuple[int, int]:
    idx = year * 12 + (month - 1) + delta
    return idx // 12, idx % 12 + 1


def _quarter_bounds(year: int, quarter: int) -> tuple[date, date]:
    """Bounds of a 0-based quarter; -1 is Q4 of the previous year."""
    year += quarter // 4
    quarter %= 4
    start, _ = _month_bounds(year, quarter * 3 + 1)
    _, end = _month_bounds(year, quarter * 3 + 3)
    return start, end


def _weekend(today: date, weeks_ahead: int) -> tuple[date, date]:
    """Fri–Sun; on Sat/Sun "this weekend" is what is left of it."""
    wd = today.weekday()  # Mon=0 .. Sun=6
    friday = today + timedelta(days=4 - wd)  # Sat/Sun: the Friday just passed
    friday += timedelta(weeks=weeks_ahead)
    start = max(friday, today)
    return start, friday + timedelta(days=2)


def fmt_range(start: date | None, end: date | None, today: date) -> str:
    """Format as ``Fri 20 – Sun 22 Nov``; the year only if not current."""

    def f(d: date) -> str:
        year = f" {d.year}" if d.year != today.year else ""
        return f"{d.strftime('%a')} {d.day} {d.strftime('%b')}{year}"

    if start and end:
        if start == end:
            return f(start)
        return f"{f(start)} – {f(end)}"
    if start:
        return f"from {f(start)}"
    if end:
        return f"until {f(end)}"
    return "any time"


def resolve(expr: DateExpr, today: date, for_stay: bool) -> Window:
    """Resolve a date expression from the LLM.

    Args:
        expr: Preset, month(+year) or explicit start/end.
        today: Reference date.
        for_stay: For a bare month, pick its next future occurrence
            (a trip) instead of the current year's (bookings).

    Returns:
        The resolved window with a human-readable label.

    Raises:
        DateResolutionError: Unknown preset or invalid date.
    """
    if expr.start or expr.end:
        try:
            start = date.fromisoformat(expr.start) if expr.start else None
            end = date.fromisoformat(expr.end) if expr.end else None
        except ValueError as exc:
            raise DateResolutionError(f"Invalid date: {exc}") from exc
        return Window(start, end, fmt_range(start, end, today), explicit=True)

    if expr.month:
        if not 1 <= expr.month <= 12:
            raise DateResolutionError(f"Invalid month {expr.month}")
        year = expr.year or today.year
        if not expr.year and for_stay and expr.month < today.month:
            year += 1  # "in March" said in November = next March
        start, end = _month_bounds(year, expr.month)
        return Window(start, end, f"{calendar.month_name[expr.month]} {year}")

    if expr.year and not expr.preset:
        return Window(date(expr.year, 1, 1), date(expr.year, 12, 31), str(expr.year))

    p = expr.preset
    y, m = today.year, today.month
    q = (m - 1) // 3
    monday = today - timedelta(days=today.weekday())
    table: dict[str, tuple[date | None, date | None]] = {
        "today": (today, today),
        "tomorrow": (today + timedelta(1), today + timedelta(1)),
        "this_weekend": _weekend(today, 0),
        "next_weekend": _weekend(today, 1),
        "this_week": (monday, monday + timedelta(6)),
        "next_week": (monday + timedelta(7), monday + timedelta(13)),
        "this_month": _month_bounds(y, m),
        "next_month": _month_bounds(*_shift_month(y, m, 1)),
        "last_month": _month_bounds(*_shift_month(y, m, -1)),
        "this_quarter": _quarter_bounds(y, q),
        "next_quarter": _quarter_bounds(y, q + 1),
        "last_quarter": _quarter_bounds(y, q - 1),
        "this_year": (date(y, 1, 1), date(y, 12, 31)),
        "last_year": (date(y - 1, 1, 1), date(y - 1, 12, 31)),
        "last_7_days": (today - timedelta(7), today),
        "last_30_days": (today - timedelta(30), today),
        "next_7_days": (today, today + timedelta(7)),
        "next_30_days": (today, today + timedelta(30)),
        "upcoming": (today, None),
        "past": (None, today - timedelta(1)),
    }
    if p not in table:
        raise DateResolutionError(f"Unknown date preset {p!r}")
    start, end = table[p]
    label = p.replace("_", " ").capitalize()
    return Window(start, end, f"{label} ({fmt_range(start, end, today)})" if start or end else label)
