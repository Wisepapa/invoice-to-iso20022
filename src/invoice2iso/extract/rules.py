"""The rules baseline: labels, regular expressions and page layout. No model, offline, deterministic.

Each field is found the way an accounts-payable clerk scans a page: find the label, read the value
after it, beside it, or under it. Checksums (IBAN, RF) decide between candidates.
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Iterator
from datetime import timedelta
from decimal import Decimal

from invoice2iso import iban, rf
from invoice2iso.fields import Extraction
from invoice2iso.parse import find_dates, parse_amount, parse_date
from invoice2iso.pdftext import Cell, Document

OWN_NAMES = ("halcyon instruments",)  # the paying company: never the creditor

_LEGAL_FORM = re.compile(
    r"(?:GmbH(?: & Co\. KG)?|AG|B\.V\.|N\.V\.|BV|NV|SRL|S\.A\.|SA|S\.à r\.l\.|S[àa]rl|SARL|Ltd|Limited|DAC|"
    r"LLP|plc|Oy|AB|ApS|KG|OG|S\.r\.l\.|S\.p\.A\.|Single Member P\.C\.|P\.C\.|"
    r"Α\.Ε\.|Ι\.Κ\.Ε\.|Ε\.Π\.Ε\.|Ο\.Ε\.|Ε\.Ε\.)$"
)
_TITLE = re.compile(r"(?i)^(?:invoice|rechnung|facture|factuur|τιμολ[οό]γιο|from|bill to|εκδότης|πελάτης)\b")
_DUE = r"due date|payment due|pay by|due|ημερομηνία λήξης|λήξη"
_INVOICE_DATE = r"invoice date|date of issue|issue date|ημερομηνία έκδοσης|(?<!due )date"
_AMOUNT_LABELS = (
    r"balance due|amount due|total due|total payable|amount payable|υπόλοιπο πληρωτέο|πληρωτέο ποσό",
    r"grand total|γενικό σύνολο|total|σύνολο",
)
_REFERENCE = r"payment reference|reference|ref|κωδικός πληρωμής|αιτιολογία πληρωμής"
_HOLDER = r"account holder|beneficiary|account name|δικαιούχος"
_INVOICE_NO = r"invoice no\.?|invoice number|invoice #|αρ\. τιμολογίου|invoice"
_QUOTE_INVOICE_NO = re.compile(
    r"(?i)quote the invoice number|invoice number .{0,20}as (?:payment )?reference|"
    r"αιτιολογία: ο αριθμός τιμολογίου"
)
_CURRENCY = re.compile(r"\b(EUR|GBP|CHF|USD|SEK|PLN|DKK)\b|(€)|(£)")
_SYMBOL = {"€": "EUR", "£": "GBP"}
_BIC = re.compile(r"\b([A-Z]{4}[A-Z]{2}[A-Z0-9]{2}(?:[A-Z0-9]{3})?)\b")
_RF = re.compile(r"\bRF\d{2}(?: ?[A-Z0-9]{1,4})+")


class RulesBackend:
    name = "rules"

    def extract(self, doc: Document, doc_id: str = "") -> Extraction:
        account_row, account = _iban(doc)
        amount, currency = _amount(doc)
        due = _due_date(doc)
        return Extraction(
            creditor_name=_creditor(doc),
            iban=account,
            bic=_bic(doc, account_row, account),
            amount=f"{amount:.2f}" if amount is not None else None,
            currency=currency,
            due_date=due.isoformat() if due else None,
            reference=_reference(doc),
        )


def _cell_below(doc: Document, r: int, cell: Cell) -> str | None:
    for row in doc.rows[r + 1 : r + 3]:
        if row.y - doc.rows[r].y > 30:
            return None
        for other in row.cells:
            if other.x0 < cell.x1 + 40 and other.x1 > cell.x0 - 5:
                return other.text
    return None


def _values(doc: Document, pattern: str) -> Iterator[str]:
    """Text after each match of a label: in the same cell, in the next cell, then in the cell below."""
    rx = re.compile(rf"(?i)(?<!\w)(?:{pattern})(?!\w)\s*[:#]?\s*")
    for r, row in enumerate(doc.rows):
        for c, cell in enumerate(row.cells):
            for match in rx.finditer(cell.text):
                rest = cell.text[match.end() :].strip()
                if rest:
                    yield rest
                if c + 1 < len(row.cells):
                    yield row.cells[c + 1].text
                below = _cell_below(doc, r, cell)
                if below:
                    yield below


def _creditor(doc: Document) -> str | None:
    def own(text: str) -> bool:
        return any(name in text.lower() for name in OWN_NAMES)

    for value in _values(doc, _HOLDER):
        if value and not own(value):
            return value.strip()
    cells = [cell for row in doc.rows for cell in row.cells if not own(cell.text)]
    for cell in cells:
        if _LEGAL_FORM.search(cell.text.strip()) and not _TITLE.match(cell.text):
            return cell.text.strip()
    top = [
        cell
        for row in doc.rows
        if row.y < doc.page_height * 0.3
        for cell in row.cells
        if not own(cell.text) and not _TITLE.match(cell.text) and not re.search(r"\d", cell.text)
    ]
    if not top:
        return None
    return max(top, key=lambda cell: (cell.size, cell.bold)).text.strip()


def _iban_at(compacted: str) -> str | None:
    for match in re.finditer(r"[A-Z]{2}\d{2}", compacted):
        start, country = match.start(), match.group(0)[:2]
        lengths = [iban.LENGTHS[country]] if country in iban.LENGTHS else range(34, 14, -1)
        for length in lengths:
            candidate = compacted[start : start + length]
            if len(candidate) == length and iban.is_valid(candidate):
                return candidate
    return None


def _iban(doc: Document) -> tuple[int | None, str | None]:
    candidates = []
    for r, row in enumerate(doc.rows):
        text = row.text
        for match in re.finditer(r"IBAN", text):
            following = doc.rows[r + 1].text if r + 1 < len(doc.rows) else ""
            found = _iban_at(iban.compact(text[match.end() :] + " " + following))
            if found:
                context = text + " " + (doc.rows[r - 1].text if r else "")
                candidates.append((r, found, context))
    if not candidates:
        found = _iban_at(iban.compact(doc.text))
        return (None, found)
    for r, found, context in candidates:
        if re.search(r"\bEUR\b|€", context):
            return r, found
    return candidates[0][:2]


def _bic(doc: Document, account_row: int | None, account: str | None) -> str | None:
    rows = (
        range(len(doc.rows))
        if account_row is None
        else range(account_row, min(account_row + 4, len(doc.rows)))
    )
    for r in rows:
        text = doc.rows[r].text
        label = re.search(r"\b(?:BIC|SWIFT)\b", text)
        if not label:
            continue
        for match in _BIC.finditer(text[label.end() :]):
            bic = match.group(1)
            if bic not in ("SWIFT",) and (account is None or bic[4:6] == account[:2]):
                return bic
    return None


def _currency_in(text: str) -> str | None:
    match = _CURRENCY.search(text)
    if not match:
        return None
    return match.group(1) or _SYMBOL[match.group(2) or match.group(3)]


def _amount(doc: Document) -> tuple[Decimal | None, str | None]:
    for labels in _AMOUNT_LABELS:
        for value in _values(doc, labels):
            value = value.split("|")[0]
            amount = parse_amount(value)
            if amount is not None and amount > 0:
                return amount, _currency_in(value) or _document_currency(doc)
    return None, _document_currency(doc)


def _document_currency(doc: Document) -> str | None:
    found = [c for row in doc.rows for c in [_currency_in(row.text)] if c]
    return Counter(found).most_common(1)[0][0] if found else None


def _invoice_date(doc: Document):
    for value in _values(doc, _INVOICE_DATE):
        found = parse_date(value)
        if found:
            return found
    dates = find_dates(doc.text)
    return dates[0][1] if dates else None


def _due_date(doc: Document):
    for value in _values(doc, _DUE):
        found = parse_date(value)
        if found:
            return found
    for row in doc.rows:
        match = re.search(r"\bby (.+)", row.text)
        if match and parse_date(match.group(1)):
            return parse_date(match.group(1))
    match = re.search(r"(?i)(\d{1,3})\s*(?:days|ημερών|ημέρες)", doc.text)
    issued = _invoice_date(doc)
    if match and issued:
        return issued + timedelta(days=int(match.group(1)))
    return None


def _invoice_number(doc: Document) -> str | None:
    for value in _values(doc, _INVOICE_NO):
        token = value.split()[0].rstrip(".,;:") if value.split() else ""
        if re.search(r"\d", token) and not parse_date(value):
            return token
    return None


def _reference(doc: Document) -> str | None:
    for row in doc.rows:
        for match in _RF.finditer(row.text):
            tokens = match.group(0).split(" ")
            while tokens:
                candidate = "".join(tokens)
                if rf.is_valid(candidate):
                    return candidate
                tokens.pop()
    if _QUOTE_INVOICE_NO.search(doc.text):
        return _invoice_number(doc)
    for row in doc.rows:
        match = re.search(r"quoting the reference (.+?)\.?$", row.text)
        if match:
            return match.group(1).strip()
        if re.search(r"quoting the invoice number", row.text):
            return _invoice_number(doc)
    for value in _values(doc, _REFERENCE):
        if value.strip():
            return value.strip().rstrip(".")
    return None
