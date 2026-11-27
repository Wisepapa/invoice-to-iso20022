"""Banking Business Days: TARGET is closed at weekends and on the five days the ECB names."""

from datetime import date

import pytest

from invoice2iso.sepa import target


@pytest.mark.parametrize(
    ("day", "closed"),
    [
        (date(2026, 11, 28), True),  # Saturday
        (date(2026, 11, 30), False),
        (date(2026, 12, 25), True),
        (date(2026, 12, 26), True),
        (date(2027, 1, 1), True),
        (date(2027, 5, 1), True),
        (date(2026, 4, 3), True),  # Good Friday (Easter Sunday 5 April 2026)
        (date(2026, 4, 6), True),  # Easter Monday
        (date(2027, 3, 26), True),  # Good Friday (Easter Sunday 28 March 2027)
        (date(2027, 3, 29), True),
        (date(2027, 3, 25), False),
    ],
)
def test_closed_days(day, closed):
    assert (not target.is_business_day(day)) is closed


def test_the_next_day_across_a_weekend():
    assert target.add_business_days(date(2026, 11, 27), 1) == date(2026, 11, 30)  # Friday -> Monday
    assert target.add_business_days(date(2026, 11, 27), 3) == date(2026, 12, 2)


def test_the_deadline_across_christmas():
    # 24 Dec 2026 is a Thursday: the 25th is a holiday and 26-27 a weekend, so +1 is Monday the 28th.
    assert target.add_business_days(date(2026, 12, 24), 1) == date(2026, 12, 28)
    assert target.add_business_days(date(2026, 12, 24), 3) == date(2026, 12, 30)


def test_the_deadline_across_easter():
    # Thursday 25 Mar 2027: Good Friday the 26th and Easter Monday the 29th are skipped, with the weekend
    assert target.add_business_days(date(2027, 3, 25), 1) == date(2027, 3, 30)
    assert target.add_business_days(date(2027, 3, 25), 2) == date(2027, 3, 31)


def test_a_start_on_a_closed_day_counts_from_the_next_open_one():
    assert target.add_business_days(date(2026, 11, 28), 1) == date(2026, 11, 30)
