from datetime import date

import pytest

from nlsearch.dates import resolve
from nlsearch.exceptions import DateResolutionError
from nlsearch.ir import DateExpr

WED = date(2026, 11, 11)
SAT = date(2026, 11, 14)
SUN = date(2026, 11, 15)


@pytest.mark.parametrize(
    ("today", "preset", "start", "end"),
    [
        (WED, "this_weekend", date(2026, 11, 13), date(2026, 11, 15)),
        (SAT, "this_weekend", SAT, date(2026, 11, 15)),
        (SUN, "this_weekend", SUN, SUN),
        (WED, "next_weekend", date(2026, 11, 20), date(2026, 11, 22)),
        (SUN, "next_weekend", date(2026, 11, 20), date(2026, 11, 22)),
        (WED, "next_week", date(2026, 11, 16), date(2026, 11, 22)),
        (WED, "last_month", date(2026, 10, 1), date(2026, 10, 31)),
        (WED, "next_month", date(2026, 12, 1), date(2026, 12, 31)),
        (date(2026, 12, 5), "next_month", date(2027, 1, 1), date(2027, 1, 31)),
        (WED, "last_quarter", date(2026, 7, 1), date(2026, 9, 30)),
        (date(2026, 2, 10), "last_quarter", date(2025, 10, 1), date(2025, 12, 31)),
        (date(2026, 11, 30), "next_quarter", date(2027, 1, 1), date(2027, 3, 31)),
        (WED, "upcoming", WED, None),
        (WED, "past", None, date(2026, 11, 10)),
    ],
)
def test_presets(today, preset, start, end):
    win = resolve(DateExpr(preset=preset), today, for_stay=False)
    assert (win.start, win.end) == (start, end)


def test_bare_month_for_a_stay_is_the_next_occurrence():
    win = resolve(DateExpr(month=3), WED, for_stay=True)
    assert (win.start, win.end) == (date(2027, 3, 1), date(2027, 3, 31))


def test_bare_month_for_bookings_is_the_current_year():
    win = resolve(DateExpr(month=3), WED, for_stay=False)
    assert win.start == date(2026, 3, 1)


def test_explicit_dates_are_kept():
    win = resolve(DateExpr(start="2026-12-20", end="2026-12-23"), WED, for_stay=True)
    assert win.explicit and (win.start, win.end) == (date(2026, 12, 20), date(2026, 12, 23))


@pytest.mark.parametrize("expr", [DateExpr(preset="someday"), DateExpr(month=13), DateExpr(start="2026-02-30")])
def test_invalid_expressions(expr):
    with pytest.raises(DateResolutionError):
        resolve(expr, WED, for_stay=True)
