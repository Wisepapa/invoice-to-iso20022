"""ISO 11649 structured creditor references ("RF" references)."""

from __future__ import annotations

import re

from invoice2iso.iban import compact, mod97

_SHAPE = re.compile(r"RF[0-9]{2}[A-Z0-9]{1,21}")


def make(body: str) -> str:
    body = compact(body)
    if not 1 <= len(body) <= 21 or not body.isalnum():
        raise ValueError(f"an RF reference body is 1-21 letters or digits, got {body!r}")
    return f"RF{98 - mod97(body + 'RF00'):02d}{body}"


def is_valid(value: str) -> bool:
    candidate = compact(value)
    return bool(_SHAPE.fullmatch(candidate)) and mod97(candidate[4:] + candidate[:4]) == 1
