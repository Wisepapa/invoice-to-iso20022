"""Draw an InvoiceSpec as a one-page text PDF in one of five layouts."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pymupdf

from invoice2iso import iban
from invoice2iso.generate.synth import InvoiceSpec

A4 = (595, 842)
LEFT, RIGHT = 50, 545
_MONTHS = (
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
)
_SYMBOLS = {"EUR": "€", "GBP": "£", "CHF": "CHF"}

EN = {
    "invoice": "INVOICE",
    "invoice_no": "Invoice no.",
    "invoice_date": "Invoice date",
    "due_date": "Due date",
    "delivery": "Delivery date",
    "bill_to": "Bill to",
    "from": "From",
    "desc": "Description",
    "qty": "Qty",
    "unit": "Unit price",
    "amount": "Amount",
    "subtotal": "Subtotal",
    "vat": "VAT {rate}%",
    "total": "Total",
    "deposit": "Deposit received",
    "balance": "Balance due",
    "bank": "Bank",
    "holder": "Account holder",
    "reference": "Payment reference",
    "terms": "Payment terms: {days} days net",
    "quote_invoice": "Please quote the invoice number as payment reference.",
    "payment": "Payment details",
    "vat_id": "VAT ID",
}
GR = {
    "invoice": "ΤΙΜΟΛΟΓΙΟ ΠΑΡΟΧΗΣ ΥΠΗΡΕΣΙΩΝ",
    "invoice_no": "Αρ. τιμολογίου",
    "invoice_date": "Ημερομηνία έκδοσης",
    "due_date": "Ημερομηνία λήξης",
    "delivery": "Ημερομηνία παράδοσης",
    "bill_to": "Πελάτης",
    "from": "Εκδότης",
    "desc": "Περιγραφή",
    "qty": "Ποσ.",
    "unit": "Τιμή μονάδας",
    "amount": "Αξία",
    "subtotal": "Καθαρή αξία",
    "vat": "ΦΠΑ {rate}%",
    "total": "Γενικό σύνολο",
    "deposit": "Προκαταβολή",
    "balance": "Υπόλοιπο πληρωτέο",
    "bank": "Τράπεζα",
    "holder": "Δικαιούχος",
    "reference": "Κωδικός πληρωμής",
    "terms": "Πληρωμή εντός {days} ημερών από την έκδοση",
    "quote_invoice": "Αιτιολογία: ο αριθμός τιμολογίου",
    "payment": "Στοιχεία πληρωμής",
    "vat_id": "ΑΦΜ",
}


def fmt_amount(value: Decimal, style: str) -> str:
    en = f"{value:,.2f}"
    whole, cents = en.split(".")
    if style == "de":
        return whole.replace(",", ".") + "," + cents
    if style == "fr":
        return whole.replace(",", " ") + "," + cents
    if style == "ch":
        return whole.replace(",", "'") + "." + cents
    return en


def fmt_date(value: date, style: str) -> str:
    return {
        "dmy_dot": f"{value.day:02d}.{value.month:02d}.{value.year}",
        "dmy_slash": f"{value.day:02d}/{value.month:02d}/{value.year}",
        "iso": value.isoformat(),
        "d_month_y": f"{value.day} {_MONTHS[value.month - 1]} {value.year}",
        "d_mon_y": f"{value.day:02d}-{_MONTHS[value.month - 1][:3]}-{value.year}",
        "month_d_y": f"{_MONTHS[value.month - 1]} {value.day}, {value.year}",
        "dmy_dash": f"{value.day:02d}-{value.month:02d}-{value.year}",
        "mon_d_y": f"{_MONTHS[value.month - 1][:3]} {value.day}, {value.year}",
    }[style]


class Page:
    """A thin drawing helper over one PyMuPDF page; every string is real, extractable text."""

    def __init__(self, doc: pymupdf.Document):
        self.page = doc.new_page(width=A4[0], height=A4[1])
        self.writer = pymupdf.TextWriter(self.page.rect)
        self.regular, self.bold = pymupdf.Font("helv"), pymupdf.Font("hebo")

    def text(
        self, x: float, y: float, s: str, size: float = 9.5, bold: bool = False, right: bool = False
    ) -> None:
        font = self.bold if bold else self.regular
        if right:
            x -= font.text_length(s, fontsize=size)
        self.writer.append((x, y), s, font=font, fontsize=size)

    def rule(self, y: float, x0: float = LEFT, x1: float = RIGHT) -> None:
        self.page.draw_line((x0, y), (x1, y), color=(0.6, 0.6, 0.6), width=0.6)

    def band(self, y: float, height: float = 16, x0: float = LEFT, x1: float = RIGHT) -> None:
        self.page.draw_rect(pymupdf.Rect(x0, y, x1, y + height), color=None, fill=(0.92, 0.92, 0.92))

    def box(self, x0: float, y0: float, x1: float, y1: float) -> None:
        self.page.draw_rect(pymupdf.Rect(x0, y0, x1, y1), color=(0.6, 0.6, 0.6), width=0.6)

    def finish(self) -> None:
        self.writer.write_text(self.page)


class Invoice:
    """Formatted strings for one spec, shared by every layout."""

    def __init__(self, spec: InvoiceSpec):
        self.s = spec
        self.t = GR if spec.layout == "greek" else EN

    def money(self, value: Decimal, with_currency: bool = True) -> str:
        number = fmt_amount(value, self.s.amount_style)
        if not with_currency:
            return number
        code, symbol = self.s.currency, _SYMBOLS[self.s.currency]
        return {
            "code_before": f"{code} {number}",
            "code_after": f"{number} {code}",
            "symbol_before": f"{symbol}{number}" if symbol != code else f"{code} {number}",
            "symbol_after": f"{number} {symbol}",
        }[self.s.currency_display]

    def date(self, value: date) -> str:
        return fmt_date(value, self.s.date_format)

    def reference_line(self) -> str:
        if self.s.reference_style == "invoice_number":
            return self.t["quote_invoice"]
        shown = iban.group(self.s.reference) if self.s.reference_style == "rf" else self.s.reference
        return f"{self.t['reference']}: {shown}"

    def terms_line(self) -> str:
        return self.t["terms"].format(days=self.s.terms_days)

    def totals(self) -> list[tuple[str, str, bool]]:
        s, t = self.s, self.t
        rate = f"{s.vat_rate.normalize():f}"
        rows = [
            (t["subtotal"], self.money(s.subtotal), False),
            (t["vat"].format(rate=rate), self.money(s.vat), False),
            (t["total"], self.money(s.total), s.deposit is None),
        ]
        if s.deposit is not None:
            rows += [
                (t["deposit"], "-" + self.money(s.deposit), False),
                (t["balance"], self.money(s.payable), True),
            ]
        return rows

    def accounts(self) -> list[tuple[str | None, tuple[str, ...], str | None]]:
        """(currency label or None, IBAN lines, BIC) for each account printed, in print order."""
        s = self.s
        main = (s.currency if s.second_account else None, s.iban_lines, s.bic)
        if not s.second_account:
            return [main]
        currency, other_iban, other_bic = s.second_account
        other = (currency, (iban.group(other_iban),), other_bic)
        return [other, main] if s.second_first else [main, other]


def _items_table(p: Page, inv: Invoice, y: float) -> float:
    t = inv.t
    p.band(y - 12)
    p.text(LEFT + 4, y, t["desc"], bold=True)
    p.text(360, y, t["qty"], bold=True, right=True)
    p.text(450, y, t["unit"], bold=True, right=True)
    p.text(RIGHT - 4, y, t["amount"], bold=True, right=True)
    y += 20
    for item in inv.s.items:
        p.text(LEFT + 4, y, item.description)
        p.text(360, y, str(item.quantity), right=True)
        p.text(450, y, inv.money(item.unit_price, with_currency=False), right=True)
        p.text(RIGHT - 4, y, inv.money(item.total, with_currency=False), right=True)
        y += 16
    p.rule(y - 8)
    return y + 8


def _totals(p: Page, inv: Invoice, y: float) -> float:
    for label, value, strong in inv.totals():
        p.text(340, y, label, bold=strong)
        p.text(RIGHT - 4, y, value, bold=strong, right=True)
        y += 15
    return y + 10


def _bank_block(p: Page, inv: Invoice, y: float, x: float = LEFT, label_width: float = 90) -> float:
    s, t = inv.s, inv.t
    p.text(x, y, f"{t['bank']}: {s.bank_name}")
    y += 14
    if s.holder_line:
        p.text(x, y, f"{t['holder']}: {s.seller.name}")
        y += 14
    for currency, lines, bic in inv.accounts():
        if currency:
            p.text(x, y, f"{currency} account", bold=True)
            y += 14
        p.text(x, y, "IBAN")
        for line in lines:
            p.text(x + label_width, y, line)
            y += 14
        if bic:
            p.text(x, y, "BIC")
            p.text(x + label_width, y, bic)
            y += 14
    return y


def _party(p: Page, x: float, y: float, party, vat_label: str, size: float = 9.5) -> float:
    for line in (party.street, party.city, party.country, f"{vat_label} {party.vat_id}"):
        p.text(x, y, line, size=size)
        y += size + 3.5
    return y


def classic(p: Page, inv: Invoice) -> None:
    s, t = inv.s, inv.t
    p.text(LEFT, 72, s.seller.name, size=15, bold=True)
    _party(p, LEFT, 90, s.seller, t["vat_id"], size=8.5)
    p.text(RIGHT, 72, t["invoice"], size=18 if s.layout != "greek" else 13, bold=True, right=True)
    meta = [(t["invoice_no"], s.invoice_no), (t["invoice_date"], inv.date(s.invoice_date))]
    if s.delivery_date:
        meta.append((t["delivery"], inv.date(s.delivery_date)))
    if s.due_printed:
        meta.append((t["due_date"], inv.date(s.due_date)))
    for k, (label, value) in enumerate(meta):
        p.text(RIGHT, 92 + 13 * k, f"{label}: {value}", right=True)
    p.text(LEFT, 170, t["bill_to"], bold=True)
    p.text(LEFT, 184, s.buyer.name)
    _party(p, LEFT, 197, s.buyer, t["vat_id"])
    y = _totals(p, inv, _items_table(p, inv, 270))
    p.box(LEFT, y, RIGHT, y + 125)
    p.text(LEFT + 8, y + 16, t["payment"], bold=True)
    y = _bank_block(p, inv, y + 32, x=LEFT + 8)
    p.text(LEFT + 8, y, inv.reference_line())
    if not s.due_printed:
        p.text(LEFT + 8, y + 14, inv.terms_line())


def modern(p: Page, inv: Invoice) -> None:
    s, t = inv.s, inv.t
    p.text(LEFT, 80, t["invoice"].title(), size=26, bold=True)
    p.text(LEFT, 120, t["from"].upper(), size=8, bold=True)
    p.text(300, 120, t["bill_to"].upper(), size=8, bold=True)
    p.text(LEFT, 134, s.seller.name, bold=True)
    p.text(300, 134, s.buyer.name, bold=True)
    _party(p, LEFT, 147, s.seller, t["vat_id"])
    _party(p, 300, 147, s.buyer, t["vat_id"])
    columns = [(t["invoice_no"], s.invoice_no), (t["invoice_date"], inv.date(s.invoice_date))]
    if s.delivery_date:
        columns.append((t["delivery"], inv.date(s.delivery_date)))
    if s.due_printed:
        columns.append((t["due_date"], inv.date(s.due_date)))
    p.band(222, 18)
    width = (RIGHT - LEFT) / len(columns)
    for k, (label, value) in enumerate(columns):
        p.text(LEFT + 6 + k * width, 234, label, size=8.5, bold=True)
        p.text(LEFT + 6 + k * width, 254, value)
    y = _totals(p, inv, _items_table(p, inv, 300))
    p.text(LEFT, y, "Pay to", size=11, bold=True)
    y = _bank_block(p, inv, y + 18, label_width=110)
    p.text(LEFT, y, inv.reference_line())
    if not s.due_printed:
        p.text(LEFT, y + 14, inv.terms_line())


def letter(p: Page, inv: Invoice) -> None:
    s = inv.s
    p.text(RIGHT, 60, s.seller.name, size=11, bold=True, right=True)
    p.text(RIGHT, 74, f"{s.seller.street} · {s.seller.city}", size=8, right=True)
    p.text(LEFT, 130, s.buyer.name)
    p.text(LEFT, 143, s.buyer.street)
    p.text(LEFT, 156, s.buyer.city)
    p.text(LEFT, 169, s.buyer.country)
    p.text(RIGHT, 215, f"{s.seller.city.split(' ', 1)[-1]}, {inv.date(s.invoice_date)}", right=True)
    p.text(LEFT, 245, f"Invoice {s.invoice_no}", size=13, bold=True)
    p.text(LEFT, 268, "Dear Sir or Madam, for our services we invoice you as follows.")
    y = _totals(p, inv, _items_table(p, inv, 300))
    if s.reference_style == "invoice_number":
        quoting = f"the invoice number {s.invoice_no} as reference"
    elif s.reference_style == "rf":
        quoting = f"the reference {iban.group(s.reference)}"
    else:
        quoting = f"the reference {s.reference}"
    when = (
        f"by {inv.date(s.due_date)}" if s.due_printed else f"within {s.terms_days} days of the invoice date"
    )
    p.text(LEFT, y + 10, f"Please transfer {inv.money(s.payable)} {when},")
    p.text(LEFT, y + 23, f"quoting {quoting}.")
    p.text(LEFT, y + 50, "Kind regards")
    p.rule(770)
    p.text(LEFT, 784, s.seller.name, size=7.5, bold=True)
    p.text(LEFT, 794, s.seller.street, size=7.5)
    p.text(LEFT, 804, s.seller.city, size=7.5)
    p.text(230, 784, f"VAT ID {s.seller.vat_id}", size=7.5)
    p.text(230, 794, f"Registered in {s.seller.country}", size=7.5)
    p.text(390, 784, s.bank_name, size=7.5)
    p.text(390, 794, "IBAN " + " ".join(s.iban_lines), size=7.5)
    if s.bic:
        p.text(390, 804, f"BIC {s.bic}", size=7.5)


def compact(p: Page, inv: Invoice) -> None:
    s = inv.s
    p.text(LEFT, 70, s.seller.name, size=13, bold=True)
    p.text(
        LEFT,
        85,
        f"{s.seller.street}, {s.seller.city}, {s.seller.country} · VAT ID {s.seller.vat_id}",
        size=8.5,
    )
    p.text(LEFT, 120, f"Invoice {s.invoice_no}", bold=True)
    dates = f"Date: {inv.date(s.invoice_date)}"
    dates += f"    Due: {inv.date(s.due_date)}" if s.due_printed else f"    Terms: {s.terms_days} days net"
    p.text(LEFT, 134, dates)
    y = 148
    if s.delivery_date:
        p.text(LEFT, y, f"Delivered: {inv.date(s.delivery_date)}")
        y += 14
    p.text(LEFT, y, f"To: {s.buyer.name}, {s.buyer.street}, {s.buyer.city}")
    y += 28
    for item in s.items:
        p.text(
            LEFT,
            y,
            f"{item.quantity} x {item.description} @ {inv.money(item.unit_price, False)}"
            f" = {inv.money(item.total, False)}",
        )
        y += 14
    p.rule(y)
    y += 16
    rate = f"{s.vat_rate.normalize():f}"
    p.text(
        LEFT, y, f"Net {inv.money(s.subtotal)} | VAT {rate}% {inv.money(s.vat)} | Total {inv.money(s.total)}"
    )
    y += 14
    if s.deposit is not None:
        p.text(
            LEFT,
            y,
            f"Deposit received {inv.money(s.deposit)} | Balance due {inv.money(s.payable)}",
            bold=True,
        )
        y += 14
    y += 14
    for currency, lines, bic in inv.accounts():
        prefix = f"{currency} account: " if currency else "Pay by bank transfer: "
        holder = f"{s.seller.name}, " if s.holder_line and not currency else ""
        p.text(LEFT, y, f"{prefix}{holder}IBAN {' '.join(lines)}" + (f", BIC {bic}" if bic else ""))
        y += 14
    p.text(LEFT, y, inv.reference_line().replace("Payment reference", "Ref"))


LAYOUTS = {"classic": classic, "modern": modern, "letter": letter, "compact": compact, "greek": classic}


def render(spec: InvoiceSpec) -> bytes:
    doc = pymupdf.open()
    doc.set_metadata(
        {
            "title": f"Synthetic invoice {spec.id}",
            "producer": "invoice2iso synthetic generator",
            "subject": "SYNTHETIC TEST DATA - not a real invoice",
        }
    )
    page = Page(doc)
    if spec.layout in LAYOUTS:
        LAYOUTS[spec.layout](page, Invoice(spec))
    else:
        from invoice2iso.generate.render_unseen import RENDERERS

        RENDERERS[spec.layout](page, Invoice(spec))
    page.page.insert_text(
        (LEFT, 832),
        f"Synthetic test invoice {spec.id}, generated data. Not a real document.",
        fontsize=6,
        color=(0.5, 0.5, 0.5),
    )
    page.finish()
    doc.subset_fonts()
    return doc.tobytes(garbage=3, deflate=True)
