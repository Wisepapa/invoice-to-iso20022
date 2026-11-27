"""One story through the SEPA Credit Transfer interbank lifecycle, from a customer's pain.001.

The debtor PSP turns the pain.001 into a pacs.008. Then, on its first five transactions:
  tx1 settles, with no R-message;
  tx2 is rejected before settlement, CNOR: the creditor PSP is not registered in the CSM;
  tx3 is returned after settlement by the beneficiary PSP, AC04: closed account;
  tx4 is recalled by the originator PSP as a duplicate (DUPL) and the beneficiary PSP refuses, CUST;
  tx5 is recalled for a technical problem (TECH) and the beneficiary PSP accepts: a pacs.004 with FOCR.
Each message is built by sepa.rtx and checked against its EPC XSD. Time limits are from the SCT Rulebook
(RB s.4.3.2, in Banking Business Days, counted by sepa.target).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta
from decimal import Decimal

from lxml import etree

from invoice2iso.sepa import pacs008, reasons, rtx, schema, target
from invoice2iso.sepa.pain001 import DEMO_DEBTOR_PSP_BIC

CSM = rtx.Party(name="Demo clearing and settlement mechanism")  # invented, and with no BIC
CSM_LABEL = "CSM (no BIC)"
P8 = f"{{{pacs008.NS}}}"
STORY = (
    "tx1 settles",
    "tx2 rejected (CNOR)",
    "tx3 returned (AC04)",
    "tx4 recalled (DUPL)",
    "tx5 recalled (TECH)",
)


@dataclass
class Step:
    number: int
    file: str
    kind: str  # pacs.008, pacs.002, pacs.004, camt.056 or camt.029
    title: str
    sender: str
    receiver: str
    xml: bytes
    end_to_end_id: str
    amount: Decimal
    creditor: str
    code: str | None = None
    meaning: str | None = None
    page: int | None = None
    limit: str | None = None
    errors: list[str] | None = None  # None: the XSD is not on this machine
    skipped_story: list[str] = field(
        default_factory=list
    )  # first step only: what the pain.001 was too short for
    left_out: list[str] = field(default_factory=list)  # first step only: no BIC, not in the pacs.008


@dataclass(frozen=True)
class _Tx:
    end_to_end_id: str
    amount: Decimal
    creditor: str
    bic: str


def _transactions(pacs: bytes) -> list[_Tx]:
    return [
        _Tx(
            tx.findtext(f"{P8}PmtId/{P8}EndToEndId"),
            Decimal(tx.findtext(f"{P8}IntrBkSttlmAmt")),
            tx.findtext(f"{P8}Cdtr/{P8}Nm"),
            tx.findtext(f"{P8}CdtrAgt/{P8}FinInstnId/{P8}BICFI"),
        )
        for tx in etree.fromstring(pacs).iter(f"{P8}CdtTrfTxInf")
    ]


def _at(day: date, hour: int = 10) -> datetime:
    return datetime.combine(day, time(hour))


def _check(xml: bytes, key: str) -> list[str] | None:
    return schema.errors(xml, key) if schema.available(key) else None


def run(pain001: bytes, created: datetime) -> list[Step]:
    """The story's steps, in order. Raises ValueError when the pain.001 has no transaction with a BIC."""
    debtor = DEMO_DEBTOR_PSP_BIC
    base = f"{debtor}-{created:%Y%m%d%H%M}"
    interbank, left_out = pacs008.from_pain001(pain001, debtor, f"{base}-P8", created)
    txs = _transactions(interbank)
    settle = date.fromisoformat(etree.fromstring(interbank).findtext(f".//{P8}IntrBkSttlmDt"))
    steps: list[Step] = []

    def add(kind, slug, title, sender, receiver, xml, tx, key, code=None, table=None, limit=None):
        n = len(steps) + 1
        reason = reasons.TABLES[table][code] if code else None
        steps.append(
            Step(
                n,
                f"{n:02d}-{kind}{slug}.xml",
                kind,
                title,
                sender,
                receiver,
                xml,
                tx.end_to_end_id,
                tx.amount,
                tx.creditor,
                code,
                reason.meaning if reason else None,
                reason.page if reason else None,
                limit,
                _check(xml, key),
            )
        )

    total = sum((t.amount for t in txs), Decimal(0))
    add(
        "pacs.008",
        "",
        f"credit transfer, {len(txs)} transactions, EUR {total:,.2f}",
        f"{debtor} (debtor PSP)",
        "creditor PSPs via the CSM",
        interbank,
        txs[0],
        "pacs.008.001.08",
    )
    steps[0].left_out = left_out
    steps[0].skipped_story = list(STORY[len(txs) :])

    def beneficiary(tx: _Tx) -> str:
        return f"{tx.bic} (beneficiary PSP)"

    sent = created.date()
    if len(txs) >= 2:  # tx2: rejected by the CSM before settlement
        tx = txs[1]
        xml = rtx.reject(
            interbank,
            tx.end_to_end_id,
            "CNOR",
            msg_id=f"{base}-RJ",
            status_id=f"{base}-RJ-1",
            created=created + timedelta(hours=1),
            originator=CSM,
            receiver_bic=debtor,
        )
        limit = target.add_business_days(sent, 1)
        add(
            "pacs.002",
            "-reject",
            "reject before settlement",
            CSM_LABEL,
            f"{debtor} (debtor PSP)",
            xml,
            tx,
            "pacs.002.001.10",
            "CNOR",
            "reject",
            f"by {limit}: same day if possible, at the latest the next Banking Business Day (RB 4.3.2.1)",
        )
    if len(txs) >= 3:  # tx3: returned by the beneficiary PSP after settlement
        tx, day = txs[2], target.add_business_days(settle, 1)
        xml = rtx.return_payment(
            interbank,
            tx.end_to_end_id,
            "AC04",
            msg_id=f"{base}-RT",
            return_id=f"{base}-RT-1",
            created=_at(day),
            settlement_date=day,
            originator=rtx.Party(bic=tx.bic),
            sender_bic=tx.bic,
            receiver_bic=debtor,
        )
        limit = target.add_business_days(settle, 3)
        add(
            "pacs.004",
            "-return",
            "return after settlement, full amount",
            beneficiary(tx),
            f"{debtor} (debtor PSP)",
            xml,
            tx,
            "pacs.004.001.09",
            "AC04",
            "return",
            f"by {limit}: within 3 Banking Business Days after the settlement date {settle} (RB 4.3.2.2)",
        )

    def recall_story(tx: _Tx, code: str, refuse: str | None, day: date, number: int) -> None:
        recall_xml = rtx.recall(
            interbank,
            tx.end_to_end_id,
            code,
            msg_id=f"{base}-RC{number}",
            cancel_id=f"{base}-RC{number}-1",
            created=_at(day),
            sender_bic=debtor,
            receiver_bic=tx.bic,
        )
        limit = target.add_business_days(settle, 10)
        add(
            "camt.056",
            "-recall",
            f"recall by the originator PSP ({code})",
            f"{debtor} (debtor PSP)",
            beneficiary(tx),
            recall_xml,
            tx,
            "camt.056.001.08",
            code,
            "recall",
            f"by {limit}: within 10 Banking Business Days of execution {settle} for {code} (RB 4.3.2.3)",
        )
        answer_day = target.add_business_days(day, 1)
        answer = rtx.answer_recall(
            recall_xml,
            interbank,
            refuse is None,
            refuse,
            msg_id=f"{base}-AN{number}",
            answer_id=f"{base}-AN{number}-1",
            created=_at(answer_day),
            settlement_date=answer_day,
        )
        limit = target.add_business_days(day, 15)
        deadline = f"by {limit}: within 15 Banking Business Days of the recall {day} (RB 4.3.2.3)"
        if refuse:
            add(
                "camt.029",
                "-recall-refused",
                "negative answer to the recall",
                beneficiary(tx),
                f"{debtor} (debtor PSP)",
                answer,
                tx,
                "camt.029.001.09",
                refuse,
                "recall-refusal",
                deadline,
            )
        else:
            add(
                "pacs.004",
                "-recall-accepted",
                "positive answer to the recall, full amount returned",
                beneficiary(tx),
                f"{debtor} (debtor PSP)",
                answer,
                tx,
                "pacs.004.001.09/recall",
                "FOCR",
                "recall-accept",
                deadline,
            )

    if len(txs) >= 4:
        recall_story(txs[3], "DUPL", "CUST", target.add_business_days(settle, 2), 1)
    if len(txs) >= 5:
        recall_story(txs[4], "TECH", None, target.add_business_days(settle, 2), 2)
    return steps


def timeline(steps: list[Step]) -> str:
    """The printed story, one block per step."""
    first = steps[0]
    lines = [f"Lifecycle of {len(steps)} messages (EPC SCT Inter-PSP, XSD per message)"]
    if first.left_out:
        lines.append(
            f"  Left out of the pacs.008, no creditor BIC (needs a BIC directory, which this demo lacks): "
            f"{', '.join(first.left_out)}"
        )
    if first.skipped_story:
        lines.append(f"  Skipped, too few transactions with a BIC: {'; '.join(first.skipped_story)}")
    for s in steps:
        lines += [
            "",
            f"Step {s.number}  {s.kind}  {s.title}",
            f"  {s.sender} -> {s.receiver}   [{s.file}]",
        ]
        if s.number == 1:
            lines.append(
                f"  Transaction: {s.end_to_end_id}, EUR {s.amount:,.2f}, {s.creditor}; settles, no R-message"
            )
        else:
            lines.append(f"  Transaction: {s.end_to_end_id}, EUR {s.amount:,.2f}, {s.creditor}")
        if s.code:
            lines.append(f"  Reason: {s.code}, {s.meaning} (IG p. {s.page})")
        if s.limit:
            lines.append(f"  Limit: {s.limit}")
        if s.errors is None:
            lines.append("  XSD: not checked (python scripts/setup.py downloads the EPC schemas)")
        elif s.errors:
            lines.append("  XSD: INVALID")
            lines += [f"    {e}" for e in s.errors]
        else:
            lines.append("  XSD: valid")
    return "\n".join(lines)
