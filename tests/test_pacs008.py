"""The debtor PSP's pacs.008: one interbank message from the customer's pain.001."""

import pytest
from lxml import etree

from invoice2iso.sepa import pacs008, schema
from sepa_fixtures import CREATED, DEBTOR_BIC, ROWS, pain001

NS = {"p": pacs008.NS}


def build(**kw):
    return pacs008.from_pain001(pain001(**kw), DEBTOR_BIC, "HALCNL2U-0001", CREATED)


def test_a_transaction_without_a_bic_is_left_out_and_reported():
    xml, skipped = build()
    tree = etree.fromstring(xml)
    ids = tree.xpath("//p:CdtTrfTxInf/p:PmtId/p:EndToEndId/text()", namespaces=NS)
    assert skipped == ["inv-003"]
    assert ids == ["inv-001", "inv-002", "inv-004", "inv-005", "inv-006"]
    assert tree.xpath("//p:GrpHdr/p:NbOfTxs/text()", namespaces=NS) == ["5"]


def test_group_header_totals_and_settlement_date_come_from_the_block():
    tree = etree.fromstring(build()[0])
    assert tree.xpath("//p:GrpHdr/p:TtlIntrBkSttlmAmt/text()", namespaces=NS) == ["9044.96"]
    assert tree.xpath("//p:GrpHdr/p:IntrBkSttlmDt/text()", namespaces=NS) == ["2026-11-30"]
    assert tree.xpath("//p:GrpHdr/p:SttlmInf/p:SttlmMtd/text()", namespaces=NS) == ["CLRG"]


def test_each_transaction_carries_the_debtor_psp_and_a_unique_tx_id():
    tree = etree.fromstring(build()[0])
    assert set(tree.xpath("//p:DbtrAgt//p:BICFI/text()", namespaces=NS)) == {DEBTOR_BIC}
    tx_ids = tree.xpath("//p:PmtId/p:TxId/text()", namespaces=NS)
    assert len(set(tx_ids)) == 5 and all(len(t) <= 35 for t in tx_ids)
    assert tree.xpath("//p:CdtTrfTxInf[1]/p:RmtInf//p:Ref/text()", namespaces=NS) == ["RF18539007547034"]


def test_nothing_left_to_send_is_an_error():
    only_unrouted = [r for r in ROWS if r[2] is None]
    with pytest.raises(ValueError, match="BIC"):
        build(rows=only_unrouted)


@pytest.mark.skipif(not schema.available("pacs.008.001.08"), reason="run python scripts/setup.py")
def test_the_message_validates_against_the_epc_xsd():
    assert schema.errors(build()[0], "pacs.008.001.08") == []
