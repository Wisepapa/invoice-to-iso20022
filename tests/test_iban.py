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


# EPC409-09 v8.0 (24 Dec 2025), section 5: the IBAN country code of every country and territory in the
# SEPA schemes' scope (French overseas regions use FR, the Crown Dependencies GB).
SEPA_IBAN_COUNTRIES = [
    "AD",
    "AL",
    "AT",
    "BE",
    "BG",
    "CH",
    "CY",
    "CZ",
    "DE",
    "DK",
    "EE",
    "ES",
    "FI",
    "FR",
    "GB",
    "GI",
    "GR",
    "HR",
    "HU",
    "IE",
    "IS",
    "IT",
    "LI",
    "LT",
    "LU",
    "LV",
    "MC",
    "MD",
    "ME",
    "MK",
    "MT",
    "NL",
    "NO",
    "PL",
    "PT",
    "RO",
    "RS",
    "SE",
    "SI",
    "SK",
    "SM",
    "VA",
]


def _bban(rng: random.Random, structure: str) -> str:
    pools = {
        "n": "0123456789",
        "a": "ABCDEFGHIJKLMNOPQRSTUVWXYZ",
        "c": "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ",
    }
    return "".join(
        rng.choice(pools[kind])
        for count, kind in iban.STRUCTURE_PART.findall(structure)
        for _ in range(int(count))
    )


def test_every_sepa_country_has_its_registry_format():
    assert sorted(iban.BBAN_STRUCTURES) == sorted(SEPA_IBAN_COUNTRIES)


def test_make_produces_valid_ibans_in_every_sepa_country():
    rng = random.Random(7)
    for country, structure in iban.BBAN_STRUCTURES.items():
        value = iban.make(country, _bban(rng, structure))
        assert len(value) == iban.LENGTHS[country]
        assert iban.is_valid(value), value


def test_a_country_outside_the_table_fails_even_when_mod97_passes():
    # Read by the rules backend from "...XR006034 ISSUED JUN 10" on an unseen layout: MOD 97-10 alone
    # passes about one random string in 97.
    junk = "XR006034ISSUEDJUN10"
    assert iban.mod97(junk[4:] + junk[:4]) == 1
    assert not iban.is_valid(junk)
    assert "XR" in iban.problem(junk)


def test_letters_where_the_registry_wants_digits_fail():
    # Check digits recomputed, so only the BBAN format is wrong: DE is 8!n10!n.
    assert not iban.is_valid(iban.make("DE", "37040044O532013000"))
    assert "format" in iban.problem(iban.make("DE", "37040044O532013000"))


def test_problem_names_what_is_wrong():
    assert iban.problem("DE89370400440532013000") is None
    assert "ISO 13616" in iban.problem("DE89370400440532013001")
    assert "22" in iban.problem(iban.make("DE", "3704004405320130"))
    assert iban.problem("not an iban") is not None


def test_belgian_national_check_digits():
    # BE: the last two BBAN digits are the first ten mod 97.
    assert iban.belgian_bban("5390075470") == "539007547034"


def test_group_prints_blocks_of_four():
    assert iban.group("GR1601101250000000012300695") == "GR16 0110 1250 0000 0001 2300 695"
