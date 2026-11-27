"""Banking Business Days: the days TARGET (T2) is open, which is what the SCT Rulebook's time limits count.

The ECB's T2 page (https://www.ecb.europa.eu/paym/target/t2/html/index.en.html, read 27 Nov 2026) says that
besides Saturdays and Sundays "T2 is also closed on" 1 January, Good Friday, Easter Monday, 1 May,
25 December and 26 December. The page lists no year, so the two Easter days are computed (Gregorian
computus), not typed in.
"""

from __future__ import annotations

from datetime import date, timedelta


def easter_sunday(year: int) -> date:
    """Anonymous Gregorian algorithm (Meeus/Jones/Butcher)."""
    a, b, c = year % 19, year // 100, year % 100
    d, e = divmod(b, 4)
    g = (b - (b + 8) // 25 + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = divmod(c, 4)
    ell = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * ell) // 451
    month, day = divmod(h + ell - 7 * m + 114, 31)
    return date(year, month, day + 1)


def closing_days(year: int) -> set[date]:
    easter = easter_sunday(year)
    return {
        date(year, 1, 1),
        easter - timedelta(days=2),  # Good Friday
        easter + timedelta(days=1),  # Easter Monday
        date(year, 5, 1),
        date(year, 12, 25),
        date(year, 12, 26),
    }


def is_business_day(day: date) -> bool:
    return day.weekday() < 5 and day not in closing_days(day.year)


def add_business_days(day: date, n: int) -> date:
    """The n-th Banking Business Day after `day` (the day itself never counts, open or not)."""
    while n > 0:
        day += timedelta(days=1)
        if is_business_day(day):
            n -= 1
    return day
