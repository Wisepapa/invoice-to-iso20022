"""R-transactions: reject, return, recall and the answers, each against the EPC XSD and the original."""

from datetime import date, datetime

import pytest
from lxml import etree

from invoice2iso.sepa import pacs008, reasons, rtx, schema
from sepa_fixtures import CREATED, DEBTOR_BIC, pain001

BENE = rtx.Party(bic="ZYXWGRB2")
CSM = rtx.Party(name="Demo clearing and settlement mechanism")
LATER = datetime(2026, 12, 1, 10, 0)
ORIGINAL, _ = pacs008.from_pain001(pain001(), DEBTOR_BIC, "HALCNL2U-0001", CREATED)
E2E = "inv-002"


def values(xml: bytes, path: str) -> list[str]:
    tree = etree.fromstring(xml)
    return tree.xpath(path, namespaces={"m": etree.QName(tree).namespace})


def original_values(path: str) -> list[str]:
    return etree.fromstring(ORIGINAL).xpath(path, namespaces={"m": pacs008.NS})


def reject(code="CNOR"):
    return rtx.reject(
        ORIGINAL,
        E2E,
        code,
        msg_id="CSM-0001",
        status_id="CSM-0001-1",
        created=CREATED,
        originator=CSM,
        receiver_bic=DEBTOR_BIC,
    )


def returned(code="AC04"):
    return rtx.return_payment(
        ORIGINAL,
        E2E,
        code,
        msg_id="ZYXW-0001",
        return_id="ZYXW-0001-1",
        created=LATER,
        settlement_date=date(2026, 12, 1),
        originator=BENE,
        sender_bic="ZYXWGRB2",
        receiver_bic=DEBTOR_BIC,
    )


def recalled(code="DUPL"):
    return rtx.recall(
        ORIGINAL,
        E2E,
        code,
        msg_id="HALC-0002",
        cancel_id="HALC-0002-1",
        created=LATER,
        sender_bic=DEBTOR_BIC,
        receiver_bic="ZYXWGRB2",
    )


def answered(accept: bool, reason=None):
    return rtx.answer_recall(
        recalled(),
        ORIGINAL,
        accept,
        reason,
        msg_id="ZYXW-0003",
        answer_id="ZYXW-0003-1",
        created=LATER,
        settlement_date=date(2026, 12, 2),
    )


def needs(message: str):
    return pytest.mark.skipif(not schema.available(message), reason="run python scripts/setup.py")


@needs("pacs.002.001.10")
def test_reject_validates():
    assert schema.errors(reject(), "pacs.002.001.10") == []


@needs("pacs.004.001.09")
def test_return_validates():
    assert schema.errors(returned(), "pacs.004.001.09") == []


@needs("camt.056.001.08")
def test_recall_validates():
    assert schema.errors(recalled(), "camt.056.001.08") == []
    assert schema.errors(recalled("TECH"), "camt.056.001.08") == []


@needs("camt.029.001.09")
def test_refusal_validates():
    assert schema.errors(answered(False, "CUST"), "camt.029.001.09") == []


@needs("pacs.004.001.09/recall")
def test_positive_answer_validates():
    assert schema.errors(answered(True), "pacs.004.001.09/recall") == []


def test_reject_copies_the_original_references():
    xml = reject()
    assert values(xml, "//m:OrgnlGrpInfAndSts/m:OrgnlMsgId/text()") == ["HALCNL2U-0001"]
    assert values(xml, "//m:OrgnlGrpInfAndSts/m:OrgnlMsgNmId/text()") == ["pacs.008.001.08"]
    assert values(xml, "//m:TxInfAndSts/m:OrgnlEndToEndId/text()") == [E2E]
    assert values(xml, "//m:TxInfAndSts/m:OrgnlTxId/text()") == original_values(
        "//m:CdtTrfTxInf[m:PmtId/m:EndToEndId='inv-002']/m:PmtId/m:TxId/text()"
    )
    assert values(xml, "//m:TxSts/text()") == ["RJCT"]
    assert values(xml, "//m:GrpSts/text()") == ["PART"]  # one of five transactions
    assert values(xml, "//m:StsRsnInf/m:Rsn/m:Cd/text()") == ["CNOR"]
    assert values(xml, "//m:OrgnlTxRef/m:IntrBkSttlmAmt/text()") == ["250.00"]
    assert values(xml, "//m:OrgnlTxRef/m:IntrBkSttlmDt/text()") == ["2026-11-30"]
    assert values(xml, "//m:OrgnlTxRef/m:Cdtr/m:Pty/m:Nm/text()") == ["Borealis Paper Oy"]
    assert values(xml, "//m:OrgnlTxRef/m:CdtrAgt//m:BICFI/text()") == ["ZYXWGRB2"]
    assert values(xml, "//m:StsRsnInf/m:Orgtr/m:Nm/text()") == ["Demo clearing and settlement mechanism"]


def test_return_returns_the_full_amount_and_copies_the_references():
    xml = returned()
    assert values(xml, "//m:TxInf/m:OrgnlIntrBkSttlmAmt/text()") == ["250.00"]
    assert values(xml, "//m:TxInf/m:RtrdIntrBkSttlmAmt/text()") == ["250.00"]
    assert values(xml, "//m:GrpHdr/m:TtlRtrdIntrBkSttlmAmt/text()") == ["250.00"]
    assert values(xml, "//m:TxInf/m:OrgnlEndToEndId/text()") == [E2E]
    assert values(xml, "//m:TxInf/m:OrgnlGrpInf/m:OrgnlMsgId/text()") == ["HALCNL2U-0001"]
    assert values(xml, "//m:RtrRsnInf/m:Rsn/m:Cd/text()") == ["AC04"]
    assert values(xml, "//m:RtrRsnInf/m:Orgtr//m:AnyBIC/text()") == ["ZYXWGRB2"]
    assert values(xml, "//m:GrpHdr/m:IntrBkSttlmDt/text()") == ["2026-12-01"]


def test_recall_copies_the_references_and_carries_the_reason():
    xml = recalled("TECH")
    assert values(xml, "//m:TxInf/m:CxlId/text()") == ["HALC-0002-1"]
    assert values(xml, "//m:TxInf/m:OrgnlEndToEndId/text()") == [E2E]
    assert values(xml, "//m:TxInf/m:OrgnlIntrBkSttlmAmt/text()") == ["250.00"]
    assert values(xml, "//m:TxInf/m:OrgnlIntrBkSttlmDt/text()") == ["2026-11-30"]
    assert values(xml, "//m:CxlRsnInf/m:Rsn/m:Cd/text()") == ["TECH"]
    assert values(xml, "//m:CxlRsnInf/m:AddtlInf/text()") == []  # IG 4.23: only with FRAD
    assert values(xml, "//m:CxlRsnInf/m:Orgtr//m:AnyBIC/text()") == [DEBTOR_BIC]


def test_refusal_names_the_recall_it_answers():
    xml = answered(False, "CUST")
    assert values(xml, "//m:TxInfAndSts/m:CxlStsRsnInf/m:AddtlInf[1]/text()") == ["ATR053/HALC-0002-1"]
    assert values(xml, "//m:Sts/m:Conf/text()") == ["RJCR"]
    assert values(xml, "//m:CxlStsRsnInf/m:Rsn/m:Cd/text()") == ["CUST"]
    assert values(xml, "//m:TxInfAndSts/m:OrgnlEndToEndId/text()") == [E2E]
    assert values(xml, "//m:TxInfAndSts/m:OrgnlGrpInf/m:OrgnlMsgId/text()") == ["HALCNL2U-0001"]


def test_positive_answer_is_a_return_with_focr():
    xml = answered(True)
    assert values(xml, "//m:RtrRsnInf/m:Rsn/m:Cd/text()") == ["FOCR"]
    assert values(xml, "//m:RtrRsnInf/m:AddtlInf/text()") == ["ATR053/HALC-0002-1"]
    assert values(xml, "//m:TxInf/m:RtrdIntrBkSttlmAmt/text()") == ["250.00"]
    assert values(xml, "//m:TxInf/m:OrgnlEndToEndId/text()") == [E2E]


@pytest.mark.parametrize(
    ("make", "bad", "allowed"),
    [
        (lambda: reject("AC04"), "AC04", "CNOR"),
        (lambda: returned("FF01"), "FF01", "AC04"),
        (lambda: recalled("CUST"), "CUST", "DUPL"),
        (lambda: answered(False, "FOCR"), "FOCR", "NOAS"),
        (lambda: answered(True, "AC04"), "AC04", "FOCR"),
    ],
)
def test_a_code_not_allowed_for_the_message_raises_naming_the_allowed_set(make, bad, allowed):
    with pytest.raises(ValueError, match=allowed) as caught:
        make()
    assert bad in str(caught.value)


def test_unknown_end_to_end_id_raises():
    with pytest.raises(ValueError, match="no-such-id"):
        rtx.reject(
            ORIGINAL, "no-such-id", "CNOR", msg_id="X", status_id="X-1", created=CREATED, originator=CSM
        )


def test_every_code_has_a_meaning_and_a_page():
    for table in reasons.TABLES.values():
        for reason in table.values():
            assert reason.meaning and reason.page > 0
    assert set(reasons.TABLES["recall"]) == {"DUPL", "TECH", "FRAD"}
    assert set(reasons.TABLES["recall-refusal"]) == {"AC04", "AM04", "ARDT", "CUST", "LEGL", "NOAS", "NOOR"}
    assert set(reasons.TABLES["recall-accept"]) == {"FOCR"}
    assert len(reasons.TABLES["reject"]) == 15 and len(reasons.TABLES["return"]) == 17
