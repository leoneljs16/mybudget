import pytest

from utils.dates import (
    add_months,
    advance_recurring,
    month_bounds,
    month_label,
    period_bounds,
)
from utils.money import format_amount, format_percent, parse_amount, percent
from utils.security import hash_pin, verify_pin


def test_parse_amount_mga():
    assert parse_amount("12 500", "MGA") == 1_250_000
    assert parse_amount("12500", "MGA") == 1_250_000
    assert parse_amount("12.500", "MGA") == 1_250_000
    assert parse_amount("1 234,50", "MGA") == 123_500  # arrondi à l'unité MGA


def test_parse_amount_eur():
    assert parse_amount("12,50", "EUR") == 1250
    assert parse_amount("12.50", "EUR") == 1250
    assert parse_amount("1 234,56 €", "EUR") == 123456


def test_parse_amount_invalid():
    for value in ("", None, "abc", "-5", "0", "0,00"):
        with pytest.raises(ValueError):
            parse_amount(value, "MGA")


def test_format_amount():
    assert format_amount(150_000, "MGA") == "1\u202f500\u202fAr"
    assert format_amount(123_456, "EUR") == "1\u202f234,56\u202f€"
    assert format_amount(-50_000, "MGA") == "-500\u202fAr"
    assert format_amount(123_456, "EUR", masked=True) == "••••••"
    assert format_amount(0, "USD") == "0,00\u202f$"


def test_percent_and_format_percent():
    assert percent(30, 100) == 30.0
    assert percent(1, 0) == 0.0
    assert format_percent(30, 0) == "30\u202f%"
    assert format_percent(12.5, 1) == "12,5\u202f%"


def test_security_pin_hash():
    stored = hash_pin("1234")
    assert "1234" not in stored
    assert stored.startswith("pbkdf2_sha256$")
    assert verify_pin("1234", stored)
    assert not verify_pin("0000", stored)
    assert not verify_pin("1234", "invalid")
    with pytest.raises(ValueError):
        hash_pin("12ab")


def test_month_bounds_and_labels():
    assert month_bounds(2026, 2) == ("2026-02-01", "2026-02-28")
    assert month_bounds(2024, 2) == ("2024-02-01", "2024-02-29")
    assert month_label(2026, 12) == "Décembre 2026"


def test_add_months_clamp():
    from datetime import date
    assert add_months(date(2026, 1, 31), 1) == date(2026, 2, 28)
    assert add_months(date(2024, 1, 31), 1) == date(2024, 2, 29)
    assert add_months(date(2026, 12, 15), 1) == date(2027, 1, 15)


def test_advance_recurring_anchor():
    from datetime import date
    anchor = date(2026, 1, 31)
    feb = advance_recurring(anchor, "monthly", anchor=anchor)
    assert feb == date(2026, 2, 28)
    mar = advance_recurring(feb, "monthly", anchor=anchor)
    assert mar == date(2026, 3, 31)
    apr = advance_recurring(mar, "monthly", anchor=anchor)
    assert apr == date(2026, 4, 30)
    leap = date(2024, 2, 29)
    assert advance_recurring(leap, "yearly", anchor=leap) == date(2025, 2, 28)
    assert advance_recurring(date(2025, 2, 28), "yearly", anchor=leap) == date(2026, 2, 28)


def test_period_bounds():
    start, end, prev_start, prev_end = period_bounds("this_month", "2026-03-15")
    assert (start, end) == ("2026-03-01", "2026-03-31")
    assert (prev_start, prev_end) == ("2026-02-01", "2026-02-28")
    start, end, _, _ = period_bounds("this_year", "2026-03-15")
    assert (start, end) == ("2026-01-01", "2026-12-31")
    assert period_bounds("all") == (None, None, None, None)
