"""The SEPA Latin character set, and converting text into it.

Sources (linked, not copied):
- EPC132-08 SCT Customer-to-PSP IG 2025 V1.0, s.1.4 "Character Set": the Latin set every PSP must support,
  and the rules for references and identifiers.
- EPC217-08 "SEPA Requirements for an Extended Character Set" V1.1, s.6.1 (the conversion table, built on
  ISO 9 and ISO 843) and s.6.2 (sender substitutes for urgent special characters).

The conversion is written as rules, not as a copy of the table. `scripts/check_epc217.py` compares it with
every row of the table that `scripts/setup.py` downloads.
"""

from __future__ import annotations

import string
import unicodedata

LATIN = frozenset(string.ascii_letters + string.digits + "/-?:().,'+ ")

# Greek capitals and small letters, one to one except theta, chi and psi (EPC217-08 table, Greek rows).
_GREEK_UPPER = [*"AVGDEZI", "TH", *"IKLMNXOPRSTYF", "CH", "PS", "O"]
_GREEK_LOWER = [*"avgdezi", "th", *"iklmnxoprsstyf", "ch", "ps", "o"]  # with final sigma
_GREEK = dict(
    zip(
        "ΑΒΓΔΕΖΗΘΙΚΛΜΝΞΟΠΡΣΤΥΦΧΨΩαβγδεζηθικλμνξοπρσςτυφχψω",
        [*_GREEK_UPPER, *_GREEK_LOWER],
        strict=True,
    )
)

# Cyrillic, as the table romanises it (the Bulgarian system: Щ is SHT, Ъ is A).
_CYRILLIC_UPPER = "АБВГДЕЖЗИЙКЛМНОПРСТУФХЦЧШЩЪЬЮЯ"
_CYRILLIC_LATIN = [*"ABVGDE", "ZH", *"ZIYKLMNOPRSTUFH", "TS", "CH", "SH", "SHT", "A", "Y", "YU", "YA"]
_CYRILLIC = {
    **dict(zip(_CYRILLIC_UPPER, _CYRILLIC_LATIN, strict=True)),
    **dict(zip(_CYRILLIC_UPPER.lower(), [s.lower() for s in _CYRILLIC_LATIN], strict=True)),
}

# Letters that do not decompose into a base letter plus marks.
_LETTERS = {
    "ß": "s", "Æ": "A", "æ": "a", "Ø": "O", "ø": "o", "Œ": "O", "œ": "o", "Đ": "D", "đ": "d", "Ł": "L",
    "ł": "l", "Ð": "D", "ð": "d", "Þ": "T", "þ": "t", "ı": "i", "Ħ": "H", "ħ": "h", "Ŧ": "T", "ŧ": "t",
    "Ĳ": "I", "ĳ": "i", "Ŀ": "L", "ŀ": "l",
}  # fmt: skip

# EPC217-08 s.6.2: best practice for the sender.
_SENDER = {"€": "E", "@": "(at)", "&": "+", "_": "-"}

# Signs the table maps to a sign other than a full stop.
_SIGNS = {
    ";": ",", "[": "(", "]": ")", "{": "(", "}": ")", "\\": "/", "|": "/", "`": "'", "~": "-", "¿": "?",
    " ": " ",
}  # fmt: skip


def is_latin(text: str) -> bool:
    return all(ch in LATIN for ch in text)


def _convert(ch: str) -> str:
    if ch in LATIN:
        return ch
    for table in (_SENDER, _SIGNS, _GREEK, _CYRILLIC, _LETTERS):
        if ch in table:
            return table[ch]
    base = "".join(c for c in unicodedata.normalize("NFD", ch) if not unicodedata.combining(c))
    if base and base != ch:
        # Wider than the table on purpose: it gives a full stop for about 90 letters with marks
        # (macron, caron, horn...); the base letter is valid Latin and keeps a name readable.
        return "".join(_convert(c) for c in base)
    return "."


def to_latin(text: str) -> str:
    """Convert to the Latin set: transliterate letters, substitute signs, a full stop for the rest."""
    text = text.replace(";", ".")  # the Greek question mark, before NFC turns it into ';'
    out, stray = [], False
    for ch in unicodedata.normalize("NFC", text):
        if unicodedata.combining(ch):  # a mark with no letter to sit on: one full stop per run
            if not stray:
                out.append(".")
            stray = True
            continue
        out.append(_convert(ch))
        stray = False
    return "".join(out)


def is_identifier(text: str) -> bool:
    """C2PSP IG s.1.4: Latin set, never starting or ending with '/', never containing '//'."""
    return (
        bool(text)
        and is_latin(text)
        and not text.startswith("/")
        and not text.endswith("/")
        and "//" not in text
    )


def to_identifier(text: str, limit: int = 35) -> str:
    """Make a reference or identifier that meets s.1.4 and fits Max35Text."""
    value = to_latin(text)
    while "//" in value:
        value = value.replace("//", "/")
    return value.strip("/")[:limit].rstrip("/")
