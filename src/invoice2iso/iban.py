"""IBAN helpers: ISO 13616 check digits, computed with ISO/IEC 7064 MOD 97-10."""

from __future__ import annotations

import re

# Same shape as the ISO 20022 type IBAN2007Identifier.
_SHAPE = re.compile(r"[A-Z]{2}[0-9]{2}[A-Z0-9]{1,30}")

# The BBAN format of every IBAN country in the SEPA schemes' scope (EPC409-09 v8.0, section 5), as the
# SWIFT IBAN Registry gives it: "8!n" is eight digits, "4!a" four capital letters, "12!c" twelve of either.
# Values from registry release 101, read from python-stdnum 2.2's parsed copy (stdnum/iban.dat), because
# swift.com refuses scripted downloads. An IBAN of any other country is refused: this project pays SEPA only.
BBAN_STRUCTURES = {
    "AD": "4!n4!n12!c", "AL": "8!n16!c", "AT": "5!n11!n", "BE": "3!n7!n2!n", "BG": "4!a4!n2!n8!c",
    "CH": "5!n12!c", "CY": "3!n5!n16!c", "CZ": "4!n16!n", "DE": "8!n10!n", "DK": "4!n9!n1!n",
    "EE": "2!n14!n", "ES": "4!n4!n1!n1!n10!n", "FI": "3!n11!n", "FR": "5!n5!n11!c2!n", "GB": "4!a6!n8!n",
    "GI": "4!a15!c", "GR": "3!n4!n16!c", "HR": "7!n10!n", "HU": "3!n4!n1!n15!n1!n", "IE": "4!a6!n8!n",
    "IS": "4!n2!n6!n10!n", "IT": "1!a5!n5!n12!c", "LI": "5!n12!c", "LT": "5!n11!n", "LU": "3!n13!c",
    "LV": "4!a13!c", "MC": "5!n5!n11!c2!n", "MD": "2!c18!c", "ME": "3!n13!n2!n", "MK": "3!n10!c2!n",
    "MT": "4!a5!n18!c", "NL": "4!a10!n", "NO": "4!n6!n1!n", "PL": "8!n16!n", "PT": "4!n4!n11!n2!n",
    "RO": "4!a16!c", "RS": "3!n13!n2!n", "SE": "3!n16!n1!n", "SI": "5!n8!n2!n", "SK": "4!n6!n10!n",
    "SM": "1!a5!n5!n12!c", "VA": "3!n15!n",
}  # fmt: skip
STRUCTURE_PART = re.compile(r"(\d+)!([nac])")
_CLASS = {"n": "[0-9]", "a": "[A-Z]", "c": "[A-Z0-9]"}
_BBAN = {
    country: re.compile("".join(f"{_CLASS[kind]}{{{count}}}" for count, kind in STRUCTURE_PART.findall(form)))
    for country, form in BBAN_STRUCTURES.items()
}
LENGTHS = {
    country: 4 + sum(int(count) for count, _ in STRUCTURE_PART.findall(form))
    for country, form in BBAN_STRUCTURES.items()
}


def compact(value: str) -> str:
    """Drop spaces, hyphens and dots, upper-case: the electronic form of a printed IBAN."""
    return re.sub(r"[\s\-.]", "", value).upper()


def mod97(text: str) -> int:
    """Letters become 10..35, then the number is taken mod 97."""
    return int("".join(str(int(ch, 36)) for ch in text)) % 97


def check_digits(country: str, bban: str) -> str:
    return f"{98 - mod97(bban + country + '00'):02d}"


def make(country: str, bban: str) -> str:
    return f"{country}{check_digits(country, bban)}{bban}"


def problem(value: str) -> str | None:
    """None for a valid IBAN of a SEPA country, else what is wrong with it."""
    candidate = compact(value)
    if not _SHAPE.fullmatch(candidate):
        return f"{value!r} does not have the shape of an IBAN"
    country, bban = candidate[:2], candidate[4:]
    if country not in BBAN_STRUCTURES:
        return f"IBAN country {country} is not in the SEPA schemes' scope (EPC409-09)"
    if len(candidate) != LENGTHS[country]:
        return f"{country} IBANs have {LENGTHS[country]} characters, this one has {len(candidate)}"
    if not _BBAN[country].fullmatch(bban):
        return f"IBAN {value} does not match the {country} format {BBAN_STRUCTURES[country]} (IBAN Registry)"
    if mod97(bban + candidate[:4]) != 1:
        return f"IBAN {value} fails the ISO 13616 check"
    return None


def is_valid(value: str) -> bool:
    return problem(value) is None


def group(value: str, size: int = 4) -> str:
    """The paper format: blocks of four, the last block shorter."""
    compacted = compact(value)
    return " ".join(compacted[i : i + size] for i in range(0, len(compacted), size))


def belgian_bban(first_ten: str) -> str:
    """Belgian BBANs end in two national check digits: the first ten digits mod 97 (00 becomes 97)."""
    check = int(first_ten) % 97 or 97
    return f"{first_ten}{check:02d}"
