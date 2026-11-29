from datetime import date, datetime
from decimal import Decimal

import pytest
from lxml import etree

from invoice2iso.fields import Extraction
from invoice2iso.sepa import schema
from invoice2iso.sepa.pain001 import DEMO_DEBTOR, NS, NotPayable, Transfer, build, transfer_from

TODAY = date(2026, 11, 27)
CREATED = datetime(2026, 11, 27, 9, 30, 0)
GOOD = Extraction(
    creditor_name="Τεχνική Μεσογείου Α.Ε.",
    iban="GR36 9990 0010 0000 0001 2300 695",
    bic="ZYXWGRA1",
    amount="1234.56",
    currency="EUR",
    due_date="2026-12-15",
    reference="RF18 5390 0754 7034",
)
needs_xsd = pytest.mark.skipif(not schema.available("pain.001.001.09"), reason="run python scripts/setup.py")


def xml(transfers):
    return build(transfers, DEMO_DEBTOR, msg_id="HALC-20261127-001", created=CREATED, today=TODAY)


def text(tree, path):
    return [e.text for e in tree.iter(f"{{{NS}}}{path}")]


def test_a_good_extraction_becomes_a_transfer():
    t = transfer_from(GOOD, "inv-001")
    assert t == Transfer(
        end_to_end_id="inv-001",
        creditor_name="Τεχνική Μεσογείου Α.Ε.",
        iban="GR3699900010000000012300695",
        bic="ZYXWGRA1",
        amount=Decimal("1234.56"),
        due_date=date(2026, 12, 15),
        reference="RF18 5390 0754 7034",
    )


@pytest.mark.parametrize(
    ("change", "reason"),
    [
        ({"currency": "USD"}, "currency USD"),
        ({"currency": None}, "no currency"),
        ({"iban": None}, "no IBAN"),
        ({"iban": "GR36 9990 0010 0000 0001 2300 696"}, "fails the ISO 13616 check"),
        ({"iban": "XR006034ISSUEDJUN10"}, "not in the SEPA schemes' scope"),
        ({"iban": "AE070331234567890123456"}, "not in the SEPA schemes' scope"),  # valid MOD 97, UAE
        ({"amount": None}, "no amount"),
        ({"amount": "0.00"}, "0.01 to 999999999.99"),
        ({"amount": "1000000000.00"}, "0.01 to 999999999.99"),
        ({"amount": "12.345"}, "two decimals"),
        ({"creditor_name": None}, "no creditor name"),
        ({"bic": "ZYXWGR"}, "not a BIC"),
        # an RF reference with a digit added or lost fails its ISO 11649 check: hold it, never pay it
        ({"reference": "RF18 5390 0754 70344"}, "fails the ISO 11649 check"),
        # a model can write an invisible format character (here U+200B, a zero-width space) inside a value.
        # It slips past the RF shape test and would go out as free text, so it is held, never stripped.
        ({"reference": "RF18 5390 0754 70​34"}, "invisible character"),
        ({"creditor_name": "Τεχνική﻿ Ιονίου Α.Ε."}, "invisible character"),
        ({"bic": "NDEA​FIHH"}, "invisible character"),
    ],
)
def test_unpayable_extractions_are_refused_with_the_reason(change, reason):
    with pytest.raises(NotPayable, match=reason):
        transfer_from(Extraction(**{**GOOD.as_dict(), **change}), "inv-001")


@needs_xsd
def test_the_file_validates_against_the_epc_xsd():
    out = xml([transfer_from(GOOD, "inv-001")])
    assert schema.errors(out, "pain.001.001.09") == []


def test_greek_name_is_sent_in_the_latin_set_and_rf_goes_structured():
    tree = etree.fromstring(xml([transfer_from(GOOD, "inv-001")]))
    assert "Techniki Mesogeioy A.E." in text(tree, "Nm")
    assert text(tree, "Cd")[-1] == "SCOR" and text(tree, "Issr") == ["ISO"]
    assert text(tree, "Ref") == ["RF18539007547034"]
    assert text(tree, "Ustrd") == []


def test_a_plain_reference_goes_unstructured_and_a_missing_bic_drops_the_creditor_agent():
    plain = Extraction(**{**GOOD.as_dict(), "reference": "INV_2026/0042", "bic": None})
    tree = etree.fromstring(xml([transfer_from(plain, "inv-002")]))
    assert text(tree, "Ustrd") == ["INV-2026/0042"]
    assert not list(tree.iter(f"{{{NS}}}CdtrAgt"))
    assert text(tree, "BICFI") == []  # the demo debtor's bank is NOTPROVIDED
    assert text(tree, "Id")[-1] != "NOTPROVIDED" and "NOTPROVIDED" in text(tree, "Id")


def test_totals_and_one_payment_block_per_execution_date():
    late = Extraction(**{**GOOD.as_dict(), "due_date": "2026-11-01", "amount": "10.00"})
    later = Extraction(**{**GOOD.as_dict(), "due_date": "2027-01-04", "amount": "0.44"})
    transfers = [transfer_from(GOOD, "a"), transfer_from(late, "b"), transfer_from(later, "c")]
    tree = etree.fromstring(xml(transfers))
    assert text(tree, "NbOfTxs") == ["3", "1", "1", "1"]
    assert text(tree, "CtrlSum") == ["1245.00", "10.00", "1234.56", "0.44"]
    # an overdue invoice is paid today, the others on their due date, in date order
    assert text(tree, "Dt") == ["2026-11-27", "2026-12-15", "2027-01-04"]


def test_output_is_deterministic():
    transfers = [transfer_from(GOOD, "inv-001")]
    assert xml(transfers) == xml(transfers)


def test_nothing_to_pay_is_an_error():
    with pytest.raises(ValueError, match="no transfers"):
        xml([])
