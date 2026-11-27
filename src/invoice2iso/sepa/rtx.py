"""R-transactions between PSPs: reject, return, recall and the two answers to a recall.

Rules are from the EPC SCT Inter-PSP Implementation Guidelines 2025 V1.0 (EPC115-06). "IG 2.2 #3.26" means
section 2.2 (Return), element number 3.26. Sections: 2.2 return pacs.004, 2.3 reject pacs.002, 2.4 recall
camt.056, 2.5 negative answer camt.029, 2.6 positive answer pacs.004.

Every function takes the original pacs.008, the transaction's EndToEndId, a reason code, and the ids and
timestamps as arguments: nothing reads the clock. The "Original Transaction Reference" of each message is,
by the IG, "an exact copy of all attributes of the received DS-02": it is copied from the pacs.008 itself.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal

from lxml import etree

from invoice2iso.sepa import pacs008, reasons, xmlbuild
from invoice2iso.sepa.charset import to_identifier, to_latin
from invoice2iso.sepa.xmlbuild import el, path

PACS002 = "urn:iso:std:iso:20022:tech:xsd:pacs.002.001.10"
PACS004 = "urn:iso:std:iso:20022:tech:xsd:pacs.004.001.09"
CAMT056 = "urn:iso:std:iso:20022:tech:xsd:camt.056.001.08"
CAMT029 = "urn:iso:std:iso:20022:tech:xsd:camt.029.001.09"
P8 = f"{{{pacs008.NS}}}"


@dataclass(frozen=True)
class Party:
    """Who initiates the R-message (AT-R002): a PSP by BIC, or a CSM with no BIC by name.

    IG 2.2 #3.27: "Limited to 'AnyBIC' for an Agent or 'Name'"; IG 2.3 #3.9: 'Name' is "to indicate the
    CSM when it has no BIC".
    """

    bic: str | None = None
    name: str | None = None


@dataclass(frozen=True)
class _Original:
    header: etree._Element
    tx: etree._Element
    msg_id: str
    end_to_end_id: str
    tx_id: str
    instr_id: str | None
    amount: str
    settle: str
    count: int


def _original(pacs: bytes, end_to_end_id: str) -> _Original:
    message = etree.fromstring(pacs).find(f"{P8}FIToFICstmrCdtTrf")
    if message is None:
        raise ValueError("not a pacs.008.001.08 message")
    header = message.find(f"{P8}GrpHdr")
    for tx in message.findall(f"{P8}CdtTrfTxInf"):
        if tx.findtext(f"{P8}PmtId/{P8}EndToEndId") == end_to_end_id:
            return _Original(
                header,
                tx,
                header.findtext(f"{P8}MsgId"),
                end_to_end_id,
                tx.findtext(f"{P8}PmtId/{P8}TxId"),
                tx.findtext(f"{P8}PmtId/{P8}InstrId"),
                tx.findtext(f"{P8}IntrBkSttlmAmt"),
                header.findtext(f"{P8}IntrBkSttlmDt"),
                len(message.findall(f"{P8}CdtTrfTxInf")),
            )
    raise ValueError(f"the pacs.008 has no transaction {end_to_end_id!r}")


# The elements of the Original Transaction Reference in the order the XSDs want them, and the ones that
# sit inside a 'Party' choice in the R-messages (IG: "Only 'Party' is allowed").
REF_FIELDS = (
    "IntrBkSttlmAmt",
    "IntrBkSttlmDt",
    "SttlmInf",
    "PmtTpInf",
    "RmtInf",
    "UltmtDbtr",
    "Dbtr",
    "DbtrAcct",
    "DbtrAgt",
    "CdtrAgt",
    "Cdtr",
    "CdtrAcct",
    "UltmtCdtr",
    "Purp",
)
PARTIES = {"UltmtDbtr", "Dbtr", "Cdtr", "UltmtCdtr"}
# The return, recall and answer messages carry the amount and date beside the reference, not inside it.
NOT_IN_PACS004_REF = {"IntrBkSttlmAmt"}
NOT_IN_CAMT056_REF = {"IntrBkSttlmAmt", "IntrBkSttlmDt"}


def _reference(parent: etree._Element, orig: _Original, leave_out: set[str] = frozenset()) -> None:
    ref = el(parent, "OrgnlTxRef")
    for tag in REF_FIELDS:
        if tag in leave_out:
            continue
        if tag == "IntrBkSttlmDt":
            el(ref, tag, orig.settle)
            continue
        source = orig.header.find(P8 + tag) if tag == "SttlmInf" else orig.tx.find(P8 + tag)
        if source is None and tag == "PmtTpInf":
            source = orig.header.find(P8 + tag)  # IG 1.20 / 2.7: in the header or in the transaction
        if source is None:
            continue
        if tag in PARTIES:
            node = el(el(ref, tag), "Pty")
            for child in source:
                xmlbuild.copy(node, child)
        else:
            xmlbuild.copy(ref, source)


def _group_info(parent: etree._Element, orig: _Original) -> None:
    info = el(parent, "OrgnlGrpInf")
    el(info, "OrgnlMsgId", orig.msg_id)
    el(info, "OrgnlMsgNmId", pacs008.NAME)


def _original_ids(parent: etree._Element, orig: _Original) -> None:
    if orig.instr_id:  # IG: mandatory if provided in the original instruction
        el(parent, "OrgnlInstrId", orig.instr_id)
    el(parent, "OrgnlEndToEndId", orig.end_to_end_id)  # AT-T014
    el(parent, "OrgnlTxId", orig.tx_id)  # AT-T054


def _orgtr(parent: etree._Element, party: Party) -> None:
    node = el(parent, "Orgtr")
    if party.name:
        el(node, "Nm", to_latin(party.name)[:70])
    if party.bic:
        path(el(node, "Id"), "OrgId/AnyBIC", party.bic)
    if not (party.name or party.bic):
        raise ValueError("the originator of an R-message needs a BIC or a name (AT-R002)")


def _agent(parent: etree._Element, tag: str, bic: str | None) -> None:
    if bic:  # only 'BICFI' is allowed (IG 2.2 #1.22-1.23, 2.3 #1.3-1.4)
        path(el(parent, tag), "FinInstnId/BICFI", bic)


def _amount(parent: etree._Element, tag: str, amount: str) -> None:
    el(parent, tag, f"{Decimal(amount):.2f}", Ccy="EUR")


def reject(
    pacs: bytes,
    end_to_end_id: str,
    reason: str,
    *,
    msg_id: str,
    status_id: str,
    created: datetime,
    originator: Party,
    sender_bic: str | None = None,
    receiver_bic: str | None = None,
) -> bytes:
    """pacs.002.001.10 rejecting one transaction of a pacs.008 (IG 2.3), before settlement."""
    reasons.check("reject", reason)
    orig = _original(pacs, end_to_end_id)
    root = xmlbuild.root(PACS002)
    report = el(root, "FIToFIPmtStsRpt")
    header = el(report, "GrpHdr")
    el(header, "MsgId", to_identifier(msg_id))
    el(header, "CreDtTm", created.isoformat(timespec="seconds"))
    _agent(header, "InstgAgt", sender_bic)
    _agent(header, "InstdAgt", receiver_bic)

    group = el(report, "OrgnlGrpInfAndSts")  # IG 2.3 #2.0: mandatory, one occurrence
    el(group, "OrgnlMsgId", orig.msg_id)
    el(group, "OrgnlMsgNmId", pacs008.NAME)  # IG 2.3 #2.2: must begin with 'pacs.008'
    # IG 2.3 #2.6, AT-R001: only "RJCT" or "PART". One transaction of several rejected is PART.
    el(group, "GrpSts", "RJCT" if orig.count == 1 else "PART")

    tx = el(report, "TxInfAndSts")
    el(tx, "StsId", to_identifier(status_id))  # IG 2.3 #3.1, AT-R003
    _original_ids(tx, orig)  # IG 2.3 #3.3-3.5
    el(tx, "TxSts", "RJCT")  # IG 2.3 #3.7, AT-R001: only "RJCT"
    info = el(tx, "StsRsnInf")  # IG 2.3 #3.8: one occurrence, here or at group level
    _orgtr(info, originator)  # IG 2.3 #3.9, AT-R002
    path(info, "Rsn/Cd", reason)  # AT-R004
    _reference(tx, orig)  # IG 2.3 #3.21
    return xmlbuild.serialise(root)


def _pacs004(
    orig: _Original,
    *,
    reason: str,
    msg_id: str,
    return_id: str,
    created: datetime,
    settlement_date: date,
    originator: Party,
    sender_bic: str | None,
    receiver_bic: str | None,
    additional: str | None = None,
) -> bytes:
    """The pacs.004.001.09 shared by a return (IG 2.2) and a positive answer to a recall (IG 2.6)."""
    root = xmlbuild.root(PACS004)
    payment = el(root, "PmtRtr")
    header = el(payment, "GrpHdr")
    el(header, "MsgId", to_identifier(msg_id))
    el(header, "CreDtTm", created.isoformat(timespec="seconds"))
    el(header, "NbOfTxs", "1")
    _amount(header, "TtlRtrdIntrBkSttlmAmt", orig.amount)  # IG #1.8: only EUR
    el(header, "IntrBkSttlmDt", settlement_date.isoformat())  # IG #1.9, AT-R005 (AT-R056 for a recall answer)
    path(el(header, "SttlmInf"), "SttlmMtd", "CLRG")  # IG #1.11
    _agent(header, "InstgAgt", sender_bic)  # the party sending the return, not the one that sent the payment
    _agent(header, "InstdAgt", receiver_bic)

    tx = el(payment, "TxInf")
    el(tx, "RtrId", to_identifier(return_id))  # IG #3.1, AT-R003, mandatory
    orig_info = el(tx, "OrgnlGrpInf")  # IG #3.2: here or in the group, not both required
    el(orig_info, "OrgnlMsgId", orig.msg_id)
    el(orig_info, "OrgnlMsgNmId", pacs008.NAME)  # IG #3.4: must begin with 'pacs.008'
    _original_ids(tx, orig)  # IG #3.6-3.8
    _amount(tx, "OrgnlIntrBkSttlmAmt", orig.amount)  # IG #3.11, AT-T002
    _amount(tx, "RtrdIntrBkSttlmAmt", orig.amount)  # IG #3.13: same as the original; the full amount
    el(tx, "ChrgBr", "SLEV")  # IG #3.20: only "SLEV"
    info = el(tx, "RtrRsnInf")  # IG #3.26: mandatory, one occurrence
    _orgtr(info, originator)  # IG #3.27, AT-R002
    path(info, "Rsn/Cd", reason)  # IG #3.28-3.29, AT-R004
    if additional:
        el(info, "AddtlInf", additional)  # IG 2.6 #3.35: "ATR053/" and the recall's reference
    _reference(tx, orig, NOT_IN_PACS004_REF)  # IG #3.32
    return xmlbuild.serialise(root)


def return_payment(
    pacs: bytes,
    end_to_end_id: str,
    reason: str,
    *,
    msg_id: str,
    return_id: str,
    created: datetime,
    settlement_date: date,
    originator: Party,
    sender_bic: str | None = None,
    receiver_bic: str | None = None,
) -> bytes:
    """pacs.004.001.09 returning, after settlement, the full amount of one transaction (IG 2.2)."""
    reasons.check("return", reason)
    return _pacs004(
        _original(pacs, end_to_end_id),
        reason=reason,
        msg_id=msg_id,
        return_id=return_id,
        created=created,
        settlement_date=settlement_date,
        originator=originator,
        sender_bic=sender_bic,
        receiver_bic=receiver_bic,
    )


def recall(
    pacs: bytes,
    end_to_end_id: str,
    reason: str,
    *,
    msg_id: str,
    cancel_id: str,
    created: datetime,
    sender_bic: str,
    receiver_bic: str,
) -> bytes:
    """camt.056.001.08 from the Originator PSP asking for one transaction back (IG 2.4).

    The Originator (AT-R002) is the sending PSP itself.
    """
    reasons.check("recall", reason)
    orig = _original(pacs, end_to_end_id)
    root = xmlbuild.root(CAMT056)
    request = el(root, "FIToFIPmtCxlReq")
    assignment = el(request, "Assgnmt")
    el(assignment, "Id", to_identifier(msg_id))
    path(el(assignment, "Assgnr"), "Agt/FinInstnId/BICFI", sender_bic)  # IG 2.4 #1.2: 'BICFI' for a PSP
    path(el(assignment, "Assgne"), "Agt/FinInstnId/BICFI", receiver_bic)  # IG 2.4 #1.3
    el(assignment, "CreDtTm", created.isoformat(timespec="seconds"))
    el(el(request, "CtrlData"), "NbOfTxs", "1")
    tx = el(el(request, "Undrlyg"), "TxInf")
    el(tx, "CxlId", to_identifier(cancel_id))  # IG #4.3, AT-R053: mandatory, carried to the Creditor Agent
    _group_info(tx, orig)  # IG #4.5: mandatory; #4.7 must begin with 'pacs.008'
    _original_ids(tx, orig)  # IG #4.10-4.11
    _amount(tx, "OrgnlIntrBkSttlmAmt", orig.amount)  # IG #4.14, mandatory
    el(tx, "OrgnlIntrBkSttlmDt", orig.settle)  # IG #4.15, AT-T051, mandatory
    info = el(tx, "CxlRsnInf")  # IG #4.18: mandatory, one occurrence
    _orgtr(info, Party(bic=sender_bic))  # IG #4.19, AT-R002
    path(info, "Rsn/Cd", reason)  # IG #4.20-4.21, AT-R051: DUPL, TECH or FRAD
    # IG #4.23, AT-R052: additional information only with FRAD, and this demo does not recall for fraud
    _reference(tx, orig, NOT_IN_CAMT056_REF)  # IG #4.24
    return xmlbuild.serialise(root)


def answer_recall(
    camt056: bytes,
    pacs: bytes,
    accept: bool,
    reason: str | None,
    *,
    msg_id: str,
    answer_id: str,
    created: datetime,
    settlement_date: date,
) -> bytes:
    """The Beneficiary PSP's answer to a recall.

    Refused: camt.029.001.09 (IG 2.5), the reason one of the AT-R057 codes. Accepted: a pacs.004.001.09
    with the reason "FOCR" (IG 2.6), the full amount returned. Either way the first additional-information
    line is "ATR053/" and the recall's CxlId, so the Originator PSP can match the answer to its request.
    """
    if accept:
        reasons.check("recall-accept", reason or "FOCR")
    else:
        reasons.check("recall-refusal", reason or "")
    recall_tree = etree.fromstring(camt056)
    q = f"{{{CAMT056}}}"
    tx = recall_tree.find(f".//{q}TxInf")
    cancel_id = tx.findtext(f"{q}CxlId")
    sender = recall_tree.findtext(f".//{q}Assgne/{q}Agt/{q}FinInstnId/{q}BICFI")  # the answerer
    receiver = recall_tree.findtext(f".//{q}Assgnr/{q}Agt/{q}FinInstnId/{q}BICFI")
    orig = _original(pacs, tx.findtext(f"{q}OrgnlEndToEndId"))
    if tx.findtext(f"{q}OrgnlGrpInf/{q}OrgnlMsgId") != orig.msg_id:
        raise ValueError("the recall is about another pacs.008")
    reference = f"ATR053/{cancel_id}"
    answerer = Party(bic=sender)

    if accept:
        return _pacs004(
            orig,
            reason="FOCR",
            msg_id=msg_id,
            return_id=answer_id,
            created=created,
            settlement_date=settlement_date,
            originator=answerer,
            sender_bic=sender,
            receiver_bic=receiver,
            additional=reference,
        )

    root = xmlbuild.root(CAMT029)
    resolution = el(root, "RsltnOfInvstgtn")
    assignment = el(resolution, "Assgnmt")
    el(assignment, "Id", to_identifier(msg_id))
    path(el(assignment, "Assgnr"), "Agt/FinInstnId/BICFI", sender)  # IG 2.5 #1.2
    path(el(assignment, "Assgne"), "Agt/FinInstnId/BICFI", receiver)  # IG 2.5 #1.3
    el(assignment, "CreDtTm", created.isoformat(timespec="seconds"))
    path(resolution, "Sts/Conf", "RJCR")  # IG 2.5 #3.1: only "RJCR"
    status = el(el(resolution, "CxlDtls"), "TxInfAndSts")  # IG #4.0, #4.3: mandatory
    el(status, "CxlStsId", to_identifier(answer_id))  # IG #4.4
    _group_info(status, orig)  # IG #4.6: mandatory; #4.8 must begin with 'pacs.008'
    _original_ids(status, orig)  # IG #4.11-4.12
    el(status, "TxCxlSts", "RJCR")  # IG #4.15: only "RJCR"
    info = el(status, "CxlStsRsnInf")  # IG #4.16: mandatory
    _orgtr(info, answerer)  # AT-C002, the Beneficiary PSP's BIC
    path(info, "Rsn/Cd", reason)  # IG #4.18-4.19, AT-R057
    el(info, "AddtlInf", reference)  # IG #4.20: the first occurrence is "ATR053/..."; LEGL and FRAD add more
    _reference(status, orig)  # IG #4.27
    return xmlbuild.serialise(root)
