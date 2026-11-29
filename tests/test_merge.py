import pytest

from invoice2iso.extract.merge import disagreed, merge_field, merge_reads
from invoice2iso.fields import FIELDS, Extraction
from invoice2iso.sepa.pain001 import NotPayable, transfer_from

GOOD = {
    "creditor_name": "Velora Logistics GmbH",
    "iban": "DE89370400440532013000",
    "bic": "COBADEFFXXX",
    "amount": "1234.50",
    "currency": "EUR",
    "due_date": "2026-03-15",
    "reference": "RF18539007547034",
}


def test_reads_that_agree_are_taken_whatever_the_spacing():
    value, decision = merge_field("iban", "DE89370400440532013000", "DE89 3704 0044 0532 0130 00")
    assert decision == "agree" and value == "DE89370400440532013000"
    assert merge_field("bic", "COBADEFF", "COBADEFFXXX")[1] == "agree"
    assert merge_field("bic", None, None) == (None, "agree")


def test_when_they_differ_the_value_that_passes_its_check_wins():
    assert merge_field("iban", "DE89370400440532013001", "DE89370400440532013000") == (
        "DE89370400440532013000",
        "read2",
    )
    assert merge_field("iban", "DE89370400440532013000", "DE8370400440532013000")[1] == "read1"
    assert merge_field("currency", "EUR", "EUF")[1] == "read1"
    assert merge_field("amount", "20716.63", "2071.5")[1] == "read1"  # the second is not 2 decimals
    assert merge_field("due_date", "2026-03-15", "2026-13-15")[1] == "read1"


def test_two_values_that_both_pass_or_both_fail_are_disagreed_and_dropped():
    assert merge_field("amount", "20716.63", "20715.63") == (None, "disagreed")
    assert merge_field("iban", "DE89370400440532013001", "DE89370400440532013002") == (None, "disagreed")
    assert merge_field("creditor_name", "Velora GmbH", "Velora Gmbh X") == (None, "disagreed")
    assert merge_field("due_date", "2026-03-15", "2026-03-16")[1] == "disagreed"


def test_a_missing_value_fails_a_required_check_but_is_a_disagreement_for_optional_fields():
    assert merge_field("iban", None, "DE89370400440532013000") == ("DE89370400440532013000", "read2")
    assert merge_field("bic", None, "COBADEFFXXX") == (None, "disagreed")  # a BIC may truly be absent
    assert merge_field("reference", "RF18539007547034", None) == (None, "disagreed")


def test_merge_reads_returns_every_field_and_the_list_of_disagreements():
    other = {**GOOD, "amount": "1234.51", "iban": "DE89370400440532013001"}
    merged, decisions = merge_reads(GOOD, other)
    assert set(merged) == set(FIELDS) == set(decisions)
    assert merged["iban"] == GOOD["iban"] and decisions["iban"] == "read1"
    assert merged["amount"] is None and disagreed(decisions) == ["amount"]


def test_the_payment_step_holds_an_invoice_with_a_disagreed_field():
    held = Extraction.from_dict({**GOOD, "amount": None, "disagreed": ["amount"]})
    with pytest.raises(NotPayable) as caught:
        transfer_from(held, "x")
    assert any("the two reads disagree on amount" in r for r in caught.value.reasons)
    assert held.disagreed == ("amount",) and "disagreed" not in held.as_dict()
    assert Extraction.from_dict(GOOD).disagreed == ()
