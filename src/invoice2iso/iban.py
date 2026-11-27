"""IBAN helpers: ISO 13616 check digits, computed with ISO/IEC 7064 MOD 97-10."""

from __future__ import annotations

import re

# Same shape as the ISO 20022 type IBAN2007Identifier.
_SHAPE = re.compile(r"[A-Z]{2}[0-9]{2}[A-Z0-9]{1,30}")

# IBAN length per country, from the SWIFT IBAN Registry (each country's registry example
# IBAN in tests/test_iban.py has this length). Only the countries this project generates.
LENGTHS = {
    "AT": 20,
    "BE": 16,
    "CH": 21,
    "DE": 22,
    "GB": 22,
    "GR": 27,
    "IE": 22,
    "LU": 20,
    "NL": 18,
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


def is_valid(value: str) -> bool:
    candidate = compact(value)
    if not _SHAPE.fullmatch(candidate):
        return False
    expected = LENGTHS.get(candidate[:2])
    if expected is not None and len(candidate) != expected:
        return False
    return mod97(candidate[4:] + candidate[:4]) == 1


def group(value: str, size: int = 4) -> str:
    """The paper format: blocks of four, the last block shorter."""
    compacted = compact(value)
    return " ".join(compacted[i : i + size] for i in range(0, len(compacted), size))


def belgian_bban(first_ten: str) -> str:
    """Belgian BBANs end in two national check digits: the first ten digits mod 97 (00 becomes 97)."""
    check = int(first_ten) % 97 or 97
    return f"{first_ten}{check:02d}"
