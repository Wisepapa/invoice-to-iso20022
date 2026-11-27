from datetime import date
from decimal import Decimal

import pytest

from invoice2iso.parse import parse_amount, parse_date


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("1.234,56", "1234.56"),  # decimal comma (DE, GR, NL, AT)
        ("1,234.56", "1234.56"),  # decimal point (IE, GB)
        ("1 234,56", "1234.56"),  # space as thousands separator
        ("1 234,56", "1234.56"),  # narrow no-break space
        ("1'234.50", "1234.50"),  # Swiss apostrophe
        ("1234.56", "1234.56"),
        ("12,50", "12.50"),
        ("1.234", "1234"),  # three digits after a single separator: thousands
        ("€ 1.234,56", "1234.56"),
        ("EUR 12.345.678,90", "12345678.90"),
        ("1.234,56 €", "1234.56"),
        ("-", None),
        ("", None),
    ],
)
def test_parse_amount(text, expected):
    result = parse_amount(text)
    assert result == (Decimal(expected) if expected else None)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("15.03.2026", date(2026, 3, 15)),
        ("15/03/2026", date(2026, 3, 15)),
        ("03/04/2026", date(2026, 4, 3)),  # numeric dates are day-first
        ("2026-03-15", date(2026, 3, 15)),
        ("15 March 2026", date(2026, 3, 15)),
        ("15-Mar-2026", date(2026, 3, 15)),
        ("March 15, 2026", date(2026, 3, 15)),
        ("Due: 1 February 2026.", date(2026, 2, 1)),
        ("31/02/2026", None),
        ("no date here", None),
    ],
)
def test_parse_date(text, expected):
    assert parse_date(text) == expected
