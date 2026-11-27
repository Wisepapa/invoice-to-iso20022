"""The debtor PSP's side of the interbank leg: a customer pain.001 becomes one pacs.008.001.08.

Every usage rule comes from the EPC SCT Inter-PSP Implementation Guidelines 2025 V1.0 (EPC115-06), section
2.1 (dataset DS-02); "IG 1.x" and "IG 2.x" below are that section's element numbers: 1.x in the group header,
2.x in each Credit Transfer Transaction Information block.
"""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from lxml import etree

from invoice2iso.sepa import pain001, xmlbuild
from invoice2iso.sepa.charset import to_identifier
from invoice2iso.sepa.xmlbuild import el, path

NS = "urn:iso:std:iso:20022:tech:xsd:pacs.008.001.08"
NAME = "pacs.008.001.08"  # IG 2.x 'Original Message Name Identification' must begin with 'pacs.008'
P = f"{{{pain001.NS}}}"


def _text(node: etree._Element, spec: str) -> str:
    found = node.find("/".join(P + t for t in spec.split("/")))
    if found is None or found.text is None:
        raise ValueError(f"pain.001 has no {spec}")
    return found.text


def from_pain001(
    pain: bytes, debtor_agent_bic: str, msg_id: str, created: datetime, block: int = 1
) -> tuple[bytes, list[str]]:
    """One pacs.008 from one payment block (PmtInf) of a pain.001.

    A pacs.008 has a single interbank settlement date (IG 1.7), so it takes one block: the one-based
    `block`, the earliest execution date first. Returns the message and the EndToEndIds left out: a
    transaction whose invoice printed no BIC has no Creditor Agent, and the XSD makes CdtrAgt mandatory
    here (IG 2.87, multiplicity 1..1, where pain.001 IG 2.114 allows it to be absent). Finding the BIC
    from the IBAN needs a BIC directory, which this demo does not have.
    """
    blocks = etree.fromstring(pain).findall(f".//{P}PmtInf")
    if not 1 <= block <= len(blocks):
        raise ValueError(f"pain.001 has {len(blocks)} payment blocks, not {block}")
    source = blocks[block - 1]
    txs = source.findall(f"{P}CdtTrfTxInf")
    routable = [tx for tx in txs if tx.find(f"{P}CdtrAgt") is not None]
    skipped = [_text(tx, "PmtId/EndToEndId") for tx in txs if tx.find(f"{P}CdtrAgt") is None]
    if not routable:
        raise ValueError("no transaction has a creditor BIC: the interbank message needs a BIC directory")

    settle = _text(source, "ReqdExctnDt/Dt")  # IG 1.7, AT-T051: the pain.001 requested execution date
    total = sum(Decimal(_text(tx, "Amt/InstdAmt")) for tx in routable)
    root = xmlbuild.root(NS)
    message = el(root, "FIToFICstmrCdtTrf")
    header = el(message, "GrpHdr")
    el(header, "MsgId", to_identifier(msg_id))  # IG 1.1, unique per instructed party
    el(header, "CreDtTm", created.isoformat(timespec="seconds"))
    el(header, "NbOfTxs", str(len(routable)))
    el(header, "TtlIntrBkSttlmAmt", f"{total:.2f}", Ccy="EUR")  # IG 1.6: only EUR
    el(header, "IntrBkSttlmDt", settle)
    # IG 1.9: CLRG, INGA or INDA. The one method every R-message's settlement information also allows.
    path(el(header, "SttlmInf"), "SttlmMtd", "CLRG")
    path(el(header, "InstgAgt"), "FinInstnId/BICFI", debtor_agent_bic)  # IG 1.32: only BICFI

    for n, tx in enumerate(routable, start=1):
        out = el(message, "CdtTrfTxInf")
        ids = el(out, "PmtId")
        end_to_end = _text(tx, "PmtId/EndToEndId")
        el(ids, "EndToEndId", end_to_end)  # IG 2.3, AT-T014: passed on unchanged
        # IG 2.4, AT-T054: the Originator PSP's own reference, mandatory, unique over time
        el(ids, "TxId", to_identifier(f"{n:03d}-{msg_id}"))
        path(out, "PmtTpInf/SvcLvl/Cd", "SEPA")  # IG 2.11: only "SEPA"
        el(out, "IntrBkSttlmAmt", f"{Decimal(_text(tx, 'Amt/InstdAmt')):.2f}", Ccy="EUR")  # IG 2.19
        el(out, "ChrgBr", "SLEV")  # IG 2.28: only "SLEV"
        xmlbuild.copy(out, source.find(f"{P}Dbtr"))  # IG 2.54: name mandatory; IG 2.55 town and country
        xmlbuild.copy(out, source.find(f"{P}DbtrAcct"))  # IG 2.77-2.79: IBAN only
        path(el(out, "DbtrAgt"), "FinInstnId/BICFI", debtor_agent_bic)  # IG 2.85, AT-D002
        xmlbuild.copy(out, tx.find(f"{P}CdtrAgt"))  # IG 2.87, AT-C002
        xmlbuild.copy(out, tx.find(f"{P}Cdtr"))  # IG 2.90, AT-E001
        xmlbuild.copy(out, tx.find(f"{P}CdtrAcct"))  # IG 2.115, AT-C001
        remittance = tx.find(f"{P}RmtInf")
        if remittance is not None:
            xmlbuild.copy(out, remittance)  # IG 2.137: either unstructured or structured, as sent
    return xmlbuild.serialise(root), skipped
