import random

import pytest

from invoice2iso import iban

# The example IBAN of each country in the SWIFT IBAN Registry.
REGISTRY_EXAMPLES = [
    "AT611904300234573201",
    "BE68539007547034",
    "CH9300762011623852957",
    "DE89370400440532013000",
    "GB82WEST12345698765432",
    "GR1601101250000000012300695",
    "IE29AIBK93115212345678",
    "LU280019400644750000",
    "NL91ABNA0417164300",
]


@pytest.mark.parametrize("value", REGISTRY_EXAMPLES)
def test_registry_examples_are_valid(value):
    assert iban.is_valid(value)


@pytest.mark.parametrize(
    "printed",
    [
        "DE89 3704 0044 0532 0130 00",  # paper format, groups of four
        "de89 3704 0044 0532 0130 00",  # lower case
        "DE89  370 400 44 0532 013000",  # irregular spacing
        "DE89-3704-0044-0532-0130-00",
    ],
)
def test_printed_forms_compact_to_the_same_iban(printed):
    assert iban.compact(printed) == "DE89370400440532013000"
    assert iban.is_valid(printed)


def test_one_wrong_digit_fails_the_checksum():
    assert not iban.is_valid("DE89370400440532013001")


def test_wrong_length_for_a_known_country_fails():
    # Check digits recomputed so only the length is wrong.
    assert not iban.is_valid(iban.make("DE", "3704004405320130"))


def test_make_produces_valid_ibans():
    rng = random.Random(7)
    for country, length in iban.LENGTHS.items():
        bban = "".join(rng.choice("0123456789") for _ in range(length - 4))
        value = iban.make(country, bban)
        assert len(value) == length
        assert iban.is_valid(value)


def test_belgian_national_check_digits():
    # BE: the last two BBAN digits are the first ten mod 97.
    assert iban.belgian_bban("5390075470") == "539007547034"


def test_group_prints_blocks_of_four():
    assert iban.group("GR1601101250000000012300695") == "GR16 0110 1250 0000 0001 2300 695"
