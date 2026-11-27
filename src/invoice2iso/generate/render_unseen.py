"""Three layouts written after the rules baseline was frozen (see git history).

They appear only in the eval set, never in the dev set the rules and the prompt were written on,
so the eval can show how each extractor copes with an invoice layout it has never seen.
"""

from __future__ import annotations

from invoice2iso import iban
from invoice2iso.generate.render import LEFT, RIGHT, Invoice, Page, _items_table, _totals

DE = {
    "desc": "Bezeichnung",
    "qty": "Menge",
    "unit": "Einzelpreis",
    "amount": "Gesamt",
    "subtotal": "Zwischensumme (netto)",
    "vat": "zzgl. {rate} % MwSt.",
    "total": "Rechnungsbetrag",
    "deposit": "abzgl. Anzahlung",
    "balance": "Zahlbetrag",
}
NL = {
    "desc": "Omschrijving",
    "qty": "Aantal",
    "unit": "Prijs",
    "amount": "Bedrag",
    "subtotal": "Subtotaal",
    "vat": "BTW {rate}%",
    "total": "Totaal",
    "deposit": "Aanbetaling",
    "balance": "Nog te betalen",
}


def _wrap(p: Page, x: float, y: float, text: str, width: float, size: float = 9.5) -> float:
    """Draw text over as many rows as it needs; returns the y below the last row."""
    line = ""
    for word in text.split(" "):
        trial = f"{line} {word}".strip()
        if p.regular.text_length(trial, fontsize=size) > width and line:
            p.text(x, y, line, size=size)
            y += size + 4
            line = word
        else:
            line = trial
    p.text(x, y, line, size=size)
    return y + size + 4


def german(p: Page, inv: Invoice) -> None:
    s = inv.s
    inv.t = {**inv.t, **DE}
    p.text(LEFT, 60, s.seller.name, size=14, bold=True)
    p.text(RIGHT, 52, s.seller.street, size=8, right=True)
    p.text(RIGHT, 62, s.seller.city, size=8, right=True)
    p.text(LEFT, 118, f"{s.seller.name} · {s.seller.street} · {s.seller.city}", size=6.5)
    p.rule(121, LEFT, 300)
    for k, line in enumerate((s.buyer.name, s.buyer.street, s.buyer.city, s.buyer.country)):
        p.text(LEFT, 136 + 13 * k, line)
    info = [("Rechnungsnummer:", s.invoice_no), ("Rechnungsdatum:", inv.date(s.invoice_date))]
    if s.delivery_date:
        info.append(("Leistungsdatum:", inv.date(s.delivery_date)))
    info.append(("Kundennummer:", f"{sum(map(ord, s.id)) * 37 % 90000 + 10000}"))
    if s.due_printed:
        info.append(("Zahlbar bis:", inv.date(s.due_date)))
    for k, (label, value) in enumerate(info):
        p.text(360, 136 + 13 * k, label, size=8.5)
        p.text(RIGHT, 136 + 13 * k, value, size=8.5, right=True)
    p.text(LEFT, 250, "Rechnung", size=14, bold=True)
    p.text(LEFT, 272, "Sehr geehrte Damen und Herren, für unsere Leistungen berechnen wir Ihnen:")
    y = _totals(p, inv, _items_table(p, inv, 300))
    if s.reference_style == "invoice_number":
        purpose = "Bitte geben Sie als Verwendungszweck die Rechnungsnummer an."
    else:
        shown = iban.group(s.reference) if s.reference_style == "rf" else s.reference
        purpose = f"Verwendungszweck: {shown}"
    when = (
        f"Bitte überweisen Sie {inv.money(s.payable)} bis zum {inv.date(s.due_date)}."
        if s.due_printed
        else f"Zahlbar innerhalb von {s.terms_days} Tagen ohne Abzug."
    )
    y = _wrap(p, LEFT, y + 10, when, RIGHT - LEFT)
    p.text(LEFT, y, purpose)
    p.text(LEFT, y + 30, "Mit freundlichen Grüßen")
    p.rule(760)
    small = 7.0
    for k, line in enumerate((s.seller.name, s.seller.street, s.seller.city)):
        p.text(LEFT, 774 + 10 * k, line, size=small)
    p.text(185, 774, f"USt-IdNr. {s.seller.vat_id}", size=small)
    p.text(185, 784, f"Registergericht {s.seller.city.split(' ', 1)[-1]}", size=small)
    p.text(185, 794, f"HRB {sum(map(ord, s.seller.name)) * 13 % 90000 + 10000}", size=small)
    for col, (currency, lines, bic) in enumerate(inv.accounts()):
        x = 320 + 115 * col
        head = f"Bankverbindung ({currency})" if currency else f"Bankverbindung: {s.bank_name}"
        rows = [head]
        if s.holder_line and not col:
            rows.append(f"Kontoinhaber: {s.seller.name}")
        rows.append("IBAN " + " ".join(lines))
        if bic:
            rows.append(f"BIC {bic}")
        for k, line in enumerate(rows):
            p.text(x, 774 + 10 * k, line, size=small)


def dutch(p: Page, inv: Invoice) -> None:
    s = inv.s
    inv.t = {**inv.t, **NL}
    p.text(LEFT, 75, "FACTUUR", size=20, bold=True)
    kvk = f"{sum(map(ord, s.seller.name)) * 7919 % 90_000_000 + 10_000_000}"
    for k, (line, bold) in enumerate(
        (
            (s.seller.name, True),
            (s.seller.street, False),
            (s.seller.city, False),
            (f"KvK {kvk}", False),
            (f"BTW-nr. {s.seller.vat_id}", False),
        )
    ):
        p.text(RIGHT, 60 + 12 * k, line, size=9 if bold else 8, bold=bold, right=True)
    p.text(LEFT, 140, "Aan:", size=8, bold=True)
    for k, line in enumerate((s.buyer.name, s.buyer.street, s.buyer.city)):
        p.text(LEFT, 153 + 12 * k, line)
    meta = [("Factuurnummer", s.invoice_no), ("Factuurdatum", inv.date(s.invoice_date))]
    if s.delivery_date:
        meta.append(("Leverdatum", inv.date(s.delivery_date)))
    if s.due_printed:
        meta.append(("Vervaldatum", inv.date(s.due_date)))
    for k, (label, value) in enumerate(meta):
        p.text(LEFT, 215 + 13 * k, label, bold=True)
        p.text(150, 215 + 13 * k, value)
    y = _totals(p, inv, _items_table(p, inv, 300))
    main_iban = " ".join(s.iban_lines)
    if s.reference_style == "invoice_number":
        quoting = "o.v.v. het factuurnummer"
    elif s.reference_style == "rf":
        quoting = f"o.v.v. betalingskenmerk {iban.group(s.reference)}"
    else:
        quoting = f"o.v.v. {s.reference}"
    when = f"vóór {inv.date(s.due_date)}" if s.due_printed else f"binnen {s.terms_days} dagen na factuurdatum"
    sentence = (
        f"Wij verzoeken u vriendelijk het bedrag van {inv.money(s.payable)} {when} over te maken op "
        f"rekeningnummer {main_iban} t.n.v. {s.seller.name}, {quoting}."
    )
    _wrap(p, LEFT, y + 10, sentence, RIGHT - LEFT)
    footer = [s.seller.name, f"KvK {kvk}", f"BTW {s.seller.vat_id}", s.bank_name]
    footer.append(f"IBAN {main_iban}" + (f" · BIC {s.bic}" if s.bic else ""))
    p.rule(782)
    p.text(LEFT, 796, " · ".join(footer), size=7)
    if s.second_account:
        currency, other, other_bic = s.second_account
        p.text(LEFT, 806, f"Rekening in {currency}: IBAN {iban.group(other)} · BIC {other_bic}", size=7)


def saas(p: Page, inv: Invoice) -> None:
    s = inv.s
    words = s.seller.name.split()
    brand = (words[1] if words[0] == "Studio" and len(words) > 1 else words[0]).lower()
    p.text(LEFT, 75, brand, size=24, bold=True)
    p.text(RIGHT, 60, "Invoice", size=9, right=True)
    p.text(RIGHT, 74, s.invoice_no, size=11, bold=True, right=True)
    p.text(RIGHT, 88, f"Issued {inv.date(s.invoice_date)}", size=8.5, right=True)
    if s.delivery_date:
        p.text(RIGHT, 100, f"Service date {inv.date(s.delivery_date)}", size=8.5, right=True)
    p.box(330, 118, RIGHT, 180)
    p.text(342, 134, "Amount due", size=8)
    p.text(342, 158, inv.money(s.payable), size=18, bold=True)
    p.text(
        342,
        173,
        f"Due {inv.date(s.due_date)}" if s.due_printed else f"Due within {s.terms_days} days of issue",
        size=8.5,
    )
    p.text(LEFT, 130, "BILLED TO", size=7.5, bold=True)
    for k, line in enumerate((s.buyer.name, s.buyer.street, s.buyer.city, s.buyer.country)):
        p.text(LEFT, 144 + 12 * k, line, size=9)
    y = _totals(p, inv, _items_table(p, inv, 240))
    p.text(LEFT, y + 4, "How to pay", size=11, bold=True)
    y += 24
    columns = [("Currency", 0), ("Account holder", 60), ("IBAN", 220)] + ([("BIC", 410)] if s.bic else [])
    p.band(y - 11, 15)
    for label, dx in columns:
        p.text(LEFT + 4 + dx, y, label, size=8, bold=True)
    y += 16
    for currency, lines, bic in inv.accounts():
        p.text(LEFT + 4, y, currency or s.currency, size=9)
        p.text(LEFT + 64, y, s.seller.name, size=9)
        for k, line in enumerate(lines):
            p.text(LEFT + 224, y + 12 * k, line, size=9)
        if bic:
            p.text(LEFT + 414, y, bic, size=9)
        y += 12 * len(lines) + 6
    if s.reference_style == "invoice_number":
        ref = "Use the invoice number as the payment reference."
    else:
        ref = f"Reference: {iban.group(s.reference) if s.reference_style == 'rf' else s.reference}"
    p.text(LEFT, y + 8, ref, size=9)
    p.rule(790)
    p.text(
        LEFT, 804, f"{s.seller.name} · {s.seller.street} · {s.seller.city} · VAT ID {s.seller.vat_id}", size=7
    )


RENDERERS = {"german": german, "dutch": dutch, "saas": saas}
