"""Build a SEPA Credit Transfer initiation (pain.001.001.09) from extracted invoice fields.

The version and every usage rule come from the EPC's SCT Customer-to-PSP Implementation Guidelines
2025 V1.0 (EPC132-08), section 2.1; "IG 2.xx" below is the guideline's index number for the element.
"""

from __future__ import annotations

import re
import unicodedata
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

from lxml import etree

from invoice2iso import iban, rf
from invoice2iso.fields import Extraction
from invoice2iso.sepa.charset import to_identifier, to_latin

NS = "urn:iso:std:iso:20022:tech:xsd:pain.001.001.09"
BIC_SHAPE = r"[A-Z0-9]{4}[A-Z]{2}[A-Z0-9]{2}([A-Z0-9]{3})?"  # BICFIDec2014Identifier, IG 2.55
RF_SHAPE = r"RF[0-9]{2}[A-Z0-9]+"
MIN_AMOUNT, MAX_AMOUNT = Decimal("0.01"), Decimal("999999999.99")  # IG 2.95, AT-T002
NOT_EURO = "currency"  # how the one final refusal reason starts


@dataclass(frozen=True)
class Debtor:
    """The paying company. With no BIC the debtor agent is sent as 'NOTPROVIDED' (IG 2.54, 2.61)."""

    name: str
    iban: str
    bic: str | None
    town: str
    country: str


# Invented, like every company in this project; the IBAN has a valid checksum and an unused bank code.
DEMO_DEBTOR = Debtor("Halcyon Instruments B.V.", "NL54HALC0417202611", None, "Utrecht", "NL")
# The demo debtor's PSP in the interbank messages: an invented BIC (bank code HALC in its IBAN is unused).
DEMO_DEBTOR_PSP_BIC = "HALCNL2U"


@dataclass(frozen=True)
class Transfer:
    end_to_end_id: str
    creditor_name: str
    iban: str
    bic: str | None
    amount: Decimal
    due_date: date | None
    reference: str | None


class NotPayable(ValueError):
    def __init__(self, invoice_id: str, reasons: list[str]):
        super().__init__(f"{invoice_id}: " + "; ".join(reasons))
        self.invoice_id, self.reasons = invoice_id, reasons

    @property
    def not_euro(self) -> bool:
        """Refused for good: SEPA moves euro only. Any other reason is a hold for a person to look at."""
        return any(r.startswith(NOT_EURO) for r in self.reasons)


def _amount(value: str | None, reasons: list[str]) -> Decimal | None:
    if value is None:
        reasons.append("no amount")
        return None
    try:
        amount = Decimal(value)
    except InvalidOperation:
        reasons.append(f"amount {value!r} is not a number")
        return None
    if amount.as_tuple().exponent < -2:
        reasons.append(f"amount {value} has more than two decimals")
    elif not MIN_AMOUNT <= amount <= MAX_AMOUNT:
        reasons.append(f"amount {value} is outside 0.01 to 999999999.99")
    return amount


def transfer_from(fields: Extraction, invoice_id: str) -> Transfer:
    """Check the extracted fields can be paid by SEPA credit transfer; refuse with every reason if not.

    The IBAN and RF checks are what stop a mis-read digit, by a person, the rules or a model, from reaching
    the bank: the account and the reference carry their own check digits.
    """
    reasons: list[str] = []
    for name, value in fields.as_dict().items():
        # A zero-width space or similar (Unicode category Cf) is invisible on screen and in the XML. In a
        # reference it slips past the RF shape test and would go out as free text, so hold the invoice.
        if isinstance(value, str) and any(unicodedata.category(c) == "Cf" for c in value):
            reasons.append(f"invisible character in {name}")
    if fields.disagreed:
        reasons.append("the two reads disagree on " + ", ".join(fields.disagreed))
    if fields.currency is None:
        reasons.append("no currency")
    elif fields.currency.upper() != "EUR":
        reasons.append(f"{NOT_EURO} {fields.currency}: SEPA credit transfers are in euro only (IG 2.95)")
    account = iban.compact(fields.iban) if fields.iban else None
    if account is None:
        reasons.append("no IBAN")
    elif problem := iban.problem(account):
        reasons.append(problem)
    bic = fields.bic.strip().upper() if fields.bic else None
    if bic is not None and not re.fullmatch(BIC_SHAPE, bic):
        reasons.append(f"{fields.bic!r} is not a BIC")
    if (
        fields.reference
        and re.fullmatch(RF_SHAPE, iban.compact(fields.reference))
        and not rf.is_valid(fields.reference)
    ):
        reasons.append(f"reference {fields.reference} fails the ISO 11649 check")
    if not fields.creditor_name:
        reasons.append("no creditor name")
    amount = _amount(fields.amount, reasons)
    due = None
    if fields.due_date:
        try:
            due = date.fromisoformat(fields.due_date)
        except ValueError:
            reasons.append(f"due date {fields.due_date!r} is not a date")
    if reasons:
        raise NotPayable(invoice_id, reasons)
    return Transfer(invoice_id, fields.creditor_name, account, bic, amount, due, fields.reference)


def _el(parent: etree._Element, tag: str, text: str | None = None, **attrib: str) -> etree._Element:
    node = etree.SubElement(parent, f"{{{NS}}}{tag}", attrib)
    if text is not None:
        node.text = text
    return node


def _path(parent: etree._Element, path: str, text: str) -> etree._Element:
    *heads, last = path.split("/")
    for tag in heads:
        parent = _el(parent, tag)
    return _el(parent, last, text)


def _total(transfers: list[Transfer]) -> str:
    return f"{sum(t.amount for t in transfers):.2f}"


def _agent(parent: etree._Element, tag: str, bic: str | None) -> None:
    fin = _el(_el(parent, tag), "FinInstnId")
    if bic:
        _el(fin, "BICFI", bic)
    else:
        _path(fin, "Othr/Id", "NOTPROVIDED")  # IG 2.61: only "NOTPROVIDED" is allowed


def _remittance(parent: etree._Element, reference: str | None) -> None:
    if not reference:
        return
    info = _el(parent, "RmtInf")  # IG 2.164: either 'Structured' or 'Unstructured'
    if rf.is_valid(reference):
        ref = _el(_el(info, "Strd"), "CdtrRefInf")
        tp = _el(ref, "Tp")
        _path(tp, "CdOrPrtry/Cd", "SCOR")  # IG 2.172: only "SCOR"
        _el(tp, "Issr", "ISO")  # IG 2.174: "ISO" for an ISO 11649 RF reference
        _el(ref, "Ref", iban.compact(reference))
    else:
        _el(info, "Ustrd", to_latin(" ".join(reference.split()))[:140])


def _transaction(parent: etree._Element, t: Transfer) -> None:
    tx = _el(parent, "CdtTrfTxInf")
    _path(tx, "PmtId/EndToEndId", to_identifier(t.end_to_end_id))  # IG 2.81, AT-T014
    _el(_el(tx, "Amt"), "InstdAmt", f"{t.amount:.2f}", Ccy="EUR")
    if t.bic:  # IG 2.114: "If the BIC is not indicated 'Creditor Agent' structure is not to be used."
        _path(tx, "CdtrAgt/FinInstnId/BICFI", t.bic)
    _el(_el(tx, "Cdtr"), "Nm", to_latin(t.creditor_name)[:70])  # IG 2.117: 70 characters
    _path(tx, "CdtrAcct/Id/IBAN", t.iban)
    _remittance(tx, t.reference)


def build(transfers: list[Transfer], debtor: Debtor, msg_id: str, created: datetime, today: date) -> bytes:
    """One pain.001 message, one payment block per execution date (the due date, or today if past)."""
    if not transfers:
        raise ValueError("no transfers to pay")
    by_date: dict[date, list[Transfer]] = defaultdict(list)
    for t in transfers:
        by_date[max(t.due_date or today, today)].append(t)

    root = etree.Element(f"{{{NS}}}Document", nsmap={None: NS})
    init = _el(root, "CstmrCdtTrfInitn")
    header = _el(init, "GrpHdr")
    _el(header, "MsgId", to_identifier(msg_id))
    _el(header, "CreDtTm", created.isoformat(timespec="seconds"))
    _el(header, "NbOfTxs", str(len(transfers)))
    _el(header, "CtrlSum", _total(transfers))
    _path(header, "InitgPty/Nm", to_latin(debtor.name)[:70])

    for n, (when, group) in enumerate(sorted(by_date.items()), start=1):
        block = _el(init, "PmtInf")
        _el(block, "PmtInfId", to_identifier(f"{msg_id}-{n}"))
        _el(block, "PmtMtd", "TRF")  # IG 2.2: only "TRF"
        _el(block, "NbOfTxs", str(len(group)))
        _el(block, "CtrlSum", _total(group))
        _path(block, "PmtTpInf/SvcLvl/Cd", "SEPA")  # IG 2.9: only "SEPA"
        _path(block, "ReqdExctnDt/Dt", when.isoformat())  # IG 2.17, AT-T013
        party = _el(block, "Dbtr")
        _el(party, "Nm", to_latin(debtor.name)[:70])  # IG 2.22, AT-P001
        # IG 2.23: a structured address, town and country. (Unstructured is still allowed: the rulebook
        # v1.2 of 30 Sep 2026 delayed its 22 Nov 2026 end date.)
        address = _el(party, "PstlAdr")
        _el(address, "TwnNm", to_latin(debtor.town)[:35])
        _el(address, "Ctry", debtor.country)
        _path(block, "DbtrAcct/Id/IBAN", iban.compact(debtor.iban))
        _agent(block, "DbtrAgt", debtor.bic)
        _el(block, "ChrgBr", "SLEV")  # IG 2.75: only "SLEV", recommended at this level
        for t in group:
            _transaction(block, t)
    return etree.tostring(root, xml_declaration=True, encoding="UTF-8", pretty_print=True)
