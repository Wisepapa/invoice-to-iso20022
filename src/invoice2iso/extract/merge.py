"""Merge two reads of one invoice, field by field: agree, or let a check decide, or hold.

- the reads agree (as the eval compares them: spacing, case and 8 v 11 character BICs do not count): take it;
- they differ and exactly one value passes that field's own check: take that one;
- otherwise the field is *disagreed*: its value is dropped and the payment step holds the invoice.

The checks are the ones the payment step already runs: the IBAN's country format and MOD 97, ISO 11649 for
an RF reference, the BIC's shape, euro. Amount and date must at least be well formed. The name has no
check. A value that is missing in one read and printed in the other counts as a disagreement for the two
optional fields (BIC, reference), since a missing BIC can be the right answer; for the rest a missing
value fails its check.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from datetime import date

from invoice2iso import iban, rf
from invoice2iso.evaluate import same
from invoice2iso.fields import FIELDS
from invoice2iso.sepa.pain001 import BIC_SHAPE, RF_SHAPE

OPTIONAL = ("bic", "reference")


def _iban_ok(value: str) -> bool:
    return iban.problem(iban.compact(value)) is None


def _bic_ok(value: str) -> bool:
    return re.fullmatch(BIC_SHAPE, value.strip().upper()) is not None


def _reference_ok(value: str) -> bool:
    """An RF reference must pass ISO 11649. Any other printed reference has no check to fail."""
    if re.fullmatch(RF_SHAPE, iban.compact(value)):
        return rf.is_valid(value)
    return True


def _amount_ok(value: str) -> bool:
    return re.fullmatch(r"\d+\.\d{2}", value.strip()) is not None


def _date_ok(value: str) -> bool:
    try:
        date.fromisoformat(value.strip())
    except ValueError:
        return False
    return True


CHECKS: dict[str, Callable[[str], bool]] = {
    "iban": _iban_ok,
    "bic": _bic_ok,
    "reference": _reference_ok,
    "amount": _amount_ok,
    "due_date": _date_ok,
    "currency": lambda v: v.strip().upper() == "EUR",
}


def passes(name: str, value: str | None) -> bool:
    if value is None:
        return False
    check = CHECKS.get(name)
    return True if check is None else check(value)


def merge_field(name: str, first: str | None, second: str | None) -> tuple[str | None, str]:
    """(value, decision). Decision: agree, read1, read2 or disagreed."""
    if same(name, first, second):
        return first, "agree"
    if name in OPTIONAL and (first is None or second is None):
        return None, "disagreed"
    ok1, ok2 = passes(name, first), passes(name, second)
    if ok1 and not ok2:
        return first, "read1"
    if ok2 and not ok1:
        return second, "read2"
    return None, "disagreed"


def merge_reads(first: dict, second: dict) -> tuple[dict, dict[str, str]]:
    """Two field dicts in, the merged dict (None where disagreed) and each field's decision out."""
    merged, decisions = {}, {}
    for name in FIELDS:
        merged[name], decisions[name] = merge_field(name, first.get(name), second.get(name))
    return merged, decisions


def disagreed(decisions: dict[str, str]) -> list[str]:
    return [name for name in FIELDS if decisions.get(name) == "disagreed"]
