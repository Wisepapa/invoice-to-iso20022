import pytest

from invoice2iso import rf


def test_iso_11649_example_is_valid():
    assert rf.is_valid("RF18 5390 0754 7034")
    assert rf.is_valid("RF18539007547034")


def test_wrong_check_digits_fail():
    assert not rf.is_valid("RF19539007547034")


@pytest.mark.parametrize("body", ["539007547034", "INV2026118", "A1"])
def test_make_round_trips(body):
    ref = rf.make(body)
    assert ref.startswith("RF")
    assert ref[4:] == body
    assert rf.is_valid(ref)


def test_body_longer_than_21_characters_is_refused():
    with pytest.raises(ValueError):
        rf.make("1" * 22)


def test_not_an_rf_reference():
    assert not rf.is_valid("INV-2026-118")
