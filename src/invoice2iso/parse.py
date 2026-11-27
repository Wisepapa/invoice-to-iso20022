"""Amounts and dates as printed on European invoices."""

from __future__ import annotations

import re
from datetime import date
from decimal import Decimal, InvalidOperation

_THOUSANDS = "   '"
_AMOUNT = re.compile(r"\d[\d.,'   ]*\d|\d")
_MONTHS = {
    m: i
    for i, names in enumerate(
        [
            ("jan", "january"),
            ("feb", "february"),
            ("mar", "march"),
            ("apr", "april"),
            ("may",),
            ("jun", "june"),
            ("jul", "july"),
            ("aug", "august"),
            ("sep", "sept", "september"),
            ("oct", "october"),
            ("nov", "november"),
            ("dec", "december"),
        ],
        start=1,
    )
    for m in names
}
_ISO = re.compile(r"\b(\d{4})-(\d{2})-(\d{2})\b")
_NUMERIC = re.compile(r"\b(\d{1,2})[./](\d{1,2})[./](\d{4})\b")
_DAY_MONTH = re.compile(r"\b(\d{1,2})[ -]([A-Za-z]{3,9})\.?[ -](\d{4})\b")
_MONTH_DAY = re.compile(r"\b([A-Za-z]{3,9}) (\d{1,2}), (\d{4})\b")


def amount_tokens(text: str) -> list[str]:
    """Number-like runs in a line, thousands separators included."""
    return [m.group(0).strip() for m in _AMOUNT.finditer(text)]


def parse_amount(text: str) -> Decimal | None:
    """Read one printed amount. The last '.' or ',' followed by exactly two digits is the decimal mark."""
    tokens = amount_tokens(text)
    if not tokens:
        return None
    token = max(tokens, key=len)
    for ch in _THOUSANDS:
        token = token.replace(ch, "")
    match = re.fullmatch(r"([\d.,]*?)[.,](\d{2})", token)
    if match:
        whole, cents = re.sub(r"[.,]", "", match.group(1)), match.group(2)
        number = f"{whole or '0'}.{cents}"
    else:
        number = re.sub(r"[.,]", "", token)
    try:
        return Decimal(number)
    except InvalidOperation:
        return None


def _safe_date(year: int, month: int, day: int) -> date | None:
    try:
        return date(year, month, day)
    except ValueError:
        return None


def find_dates(text: str) -> list[tuple[int, date]]:
    """Every date in the text with its position; numeric dates are read day-first."""
    found: list[tuple[int, date]] = []
    for m in _ISO.finditer(text):
        found.append((m.start(), _safe_date(int(m[1]), int(m[2]), int(m[3]))))
    for m in _NUMERIC.finditer(text):
        found.append((m.start(), _safe_date(int(m[3]), int(m[2]), int(m[1]))))
    for m in _DAY_MONTH.finditer(text):
        month = _MONTHS.get(m[2].lower())
        if month:
            found.append((m.start(), _safe_date(int(m[3]), month, int(m[1]))))
    for m in _MONTH_DAY.finditer(text):
        month = _MONTHS.get(m[1].lower())
        if month:
            found.append((m.start(), _safe_date(int(m[3]), month, int(m[2]))))
    return sorted((pos, d) for pos, d in found if d is not None)


def parse_date(text: str) -> date | None:
    dates = find_dates(text)
    return dates[0][1] if dates else None
