"""Each SEPA rule the XSD does not check: a valid file, and mutations that fire one rule each."""

from datetime import date, datetime

import pytest
from lxml import etree

from invoice2iso.fields import Extraction
from invoice2iso.sepa import rules, schema
from invoice2iso.sepa.pain001 import DEMO_DEBTOR, NS, build, transfer_from

GOOD = Extraction(
    creditor_name="Τεχνική Μεσογείου Α.Ε.",
    iban="GR36 9990 0010 0000 0001 2300 695",
    bic="ZYXWGRA1",
    amount="1234.56",
    currency="EUR",
    due_date="2026-12-15",
    reference="RF18 5390 0754 7034",
)
PLAIN = Extraction(**{**GOOD.as_dict(), "reference": "INV-2026/0042", "bic": None, "amount": "10.00"})


def valid_file() -> bytes:
    transfers = [transfer_from(GOOD, "inv-001"), transfer_from(PLAIN, "inv-002")]
    return build(
        transfers, DEMO_DEBTOR, "HALC-20261127-001", datetime(2026, 11, 27, 9, 30), date(2026, 11, 27)
    )


def q(tag: str) -> str:
    return f"{{{NS}}}{tag}"


def first(tree, path: str):
    found = tree.find(".//" + "/".join(q(t) for t in path.split("/")))
    assert found is not None, path
    return found


def text(path: str, value: str):
    def change(tree):
        first(tree, path).text = value

    return change


def drop(path: str):
    def change(tree):
        node = first(tree, path)
        node.getparent().remove(node)

    return change


def add(path: str, tag: str, value: str | None = None):
    def change(tree):
        etree.SubElement(first(tree, path), q(tag)).text = value

    return change


def hybrid_without_country(tree):
    add("Dbtr/PstlAdr", "AdrLine", "Oudegracht 12")(tree)
    drop("Dbtr/PstlAdr/Ctry")(tree)


def unstructured(tree):
    address = first(tree, "Dbtr/PstlAdr")
    for child in list(address):
        address.remove(child)
    etree.SubElement(address, q("Ctry")).text = "NL"
    etree.SubElement(address, q("AdrLine")).text = "Oudegracht 12, 3511 AB Utrecht"


def unstructured_with_street(tree):
    address = first(tree, "Dbtr/PstlAdr")
    for child in list(address):
        address.remove(child)
    etree.SubElement(address, q("StrtNm")).text = "Oudegracht"
    etree.SubElement(address, q("Ctry")).text = "NL"
    etree.SubElement(address, q("AdrLine")).text = "Oudegracht 12, 3511 AB Utrecht"


MUTATIONS = {
    "charset": [text("Cdtr/Nm", "Τεχνική Μεσογείου")],  # Greek sent as is, not converted
    "identifier": [text("EndToEndId", "inv//001"), text("MsgId", "/HALC-20261127-001")],
    "empty": [add("CdtTrfTxInf", "Purp")],
    "euro": [lambda tree: first(tree, "InstdAmt").set("Ccy", "USD")],
    "count": [text("GrpHdr/NbOfTxs", "3"), text("PmtInf/NbOfTxs", "1")],
    "sum": [text("GrpHdr/CtrlSum", "1244.55"), text("PmtInf/CtrlSum", "1244.57")],
    "iban": [
        text("CdtrAcct/Id/IBAN", "GR3699900010000000012300696"),
        text("DbtrAcct/Id/IBAN", "XR006034ISSUEDJUN10"),
    ],
    "debtor-agent": [text("DbtrAgt/FinInstnId/Othr/Id", "UNKNOWN")],
    "remittance": [add("RmtInf", "Ustrd", "INV 2026 0041")],
    "structured-140": [add("Strd", "AddtlRmtInf", "Invoice 2026-0041 for the October service visit")],
    "rf": [text("CdtrRefInf/Ref", "RF18539007547035"), drop("CdtrRefInf/Tp/Issr")],
    "address": [drop("Dbtr/PstlAdr/TwnNm"), hybrid_without_country, unstructured_with_street],
}


def findings(change=None) -> list[rules.Finding]:
    tree = etree.fromstring(valid_file())
    if change:
        change(tree)
    return rules.check(tree)


def test_every_rule_has_a_mutation_that_fires_it():
    assert set(MUTATIONS) == set(rules.RULES)


def test_every_rule_cites_its_source():
    for rule in rules.RULES.values():
        assert rule.source and rule.text, rule.id


def test_the_valid_file_breaks_no_rule():
    assert findings() == []


@pytest.mark.parametrize(
    ("rule", "change"),
    [(rule, change) for rule, changes in MUTATIONS.items() for change in changes],
    ids=[f"{rule}-{n}" for rule, changes in MUTATIONS.items() for n in range(len(changes))],
)
def test_each_mutation_fires_its_rule_and_no_other(rule, change):
    fired = findings(change)
    assert fired, rule
    assert {f.rule for f in fired} == {rule}, fired


def test_hybrid_and_unstructured_addresses_are_allowed():
    # The end of unstructured addresses (22 Nov 2026) was delayed by the rulebook v1.2 of 30 Sep 2026.
    assert findings(add("Dbtr/PstlAdr", "AdrLine", "Oudegracht 12")) == []
    assert findings(unstructured) == []


def test_a_finding_says_where():
    (finding,) = findings(text("Cdtr/Nm", "Τεχνική"))
    assert finding.where == "CstmrCdtTrfInitn/PmtInf/CdtTrfTxInf[1]/Cdtr/Nm"
    assert "Τ" in finding.message


def test_structured_remittance_counts_tags_and_data_up_to_140():
    # IG 2.166: the tags and data inside <Strd>, without <Strd> itself. The builder's longest RF
    # (25 characters) stays well inside the limit.
    tree = etree.fromstring(valid_file())
    assert rules.inner_length(first(tree, "Strd")) == len(
        "<CdtrRefInf><Tp><CdOrPrtry><Cd>SCOR</Cd></CdOrPrtry><Issr>ISO</Issr></Tp>"
        "<Ref>RF18539007547034</Ref></CdtrRefInf>"
    )


@pytest.mark.skipif(not schema.available("pain.001.001.09"), reason="run python scripts/setup.py")
def test_validate_runs_the_xsd_and_the_rules():
    assert rules.validate(valid_file()) == []
    broken = valid_file().replace(b"<PmtMtd>TRF</PmtMtd>", b"<PmtMtd>CHK</PmtMtd>")
    assert {f.rule for f in rules.validate(broken)} == {"xsd"}
    assert [f.rule for f in rules.validate(b"<Document>")] == ["xml"]
