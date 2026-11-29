"""Synthetic invoice specs with exact ground truth.

Every company is invented, every IBAN is random with a valid checksum, and each hard case the
eval cares about is placed on a fixed number of invoices, so the same seed gives the same set.
"""

from __future__ import annotations

import random
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal

from invoice2iso import iban, rf

CENT = Decimal("0.01")
DIGITS = "0123456789"
UPPER = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
OWN_GROUP = "Halcyon Instruments"  # the (invented) company whose accounts-payable team pays these invoices


@dataclass(frozen=True)
class Country:
    code: str
    name: str
    currency: str
    vat_rate: Decimal
    amount_style: str  # de 1.234,56 | en 1,234.56 | fr 1 234,56 | ch 1'234.56
    date_formats: tuple[str, ...]
    places: tuple[tuple[str, str], ...]
    streets: tuple[str, ...]
    legal_forms: tuple[str, ...]


COUNTRIES = {
    c.code: c
    for c in [
        Country(
            "DE",
            "Germany",
            "EUR",
            Decimal("19"),
            "de",
            ("dmy_dot", "d_month_y"),
            (("20457", "Hamburg"), ("80331", "München"), ("50667", "Köln")),
            ("Hafenstraße", "Lindenallee", "Am Kanal"),
            ("GmbH", "AG", "GmbH & Co. KG"),
        ),
        Country(
            "AT",
            "Austria",
            "EUR",
            Decimal("20"),
            "de",
            ("dmy_dot",),
            (("1010", "Wien"), ("4020", "Linz"), ("8010", "Graz")),
            ("Ringstraße", "Mühlgasse", "Hauptplatz"),
            ("GmbH", "AG"),
        ),
        Country(
            "NL",
            "Netherlands",
            "EUR",
            Decimal("21"),
            "de",
            ("dmy_slash", "d_mon_y", "iso"),
            (("1012 AB", "Amsterdam"), ("3011 AA", "Rotterdam"), ("3511 AA", "Utrecht")),
            ("Keizersgracht", "Havenweg", "Stationsplein"),
            ("B.V.", "N.V."),
        ),
        Country(
            "BE",
            "Belgium",
            "EUR",
            Decimal("21"),
            "fr",
            ("dmy_slash", "dmy_dot"),
            (("1000", "Brussel"), ("2000", "Antwerpen"), ("9000", "Gent")),
            ("Kerkstraat", "Stationsstraat", "Rue du Moulin"),
            ("BV", "NV", "SRL"),
        ),
        Country(
            "LU",
            "Luxembourg",
            "EUR",
            Decimal("17"),
            "fr",
            ("dmy_slash", "d_month_y"),
            (("L-1611", "Luxembourg"), ("L-4002", "Esch-sur-Alzette")),
            ("Rue du Marché", "Avenue de la Gare"),
            ("S.A.", "S.à r.l."),
        ),
        Country(
            "IE",
            "Ireland",
            "EUR",
            Decimal("23"),
            "en",
            ("dmy_slash", "d_month_y", "month_d_y"),
            (("D02 X285", "Dublin"), ("T12 R2NN", "Cork"), ("H91 E2K3", "Galway")),
            ("Harbour Road", "Main Street", "Mill Lane"),
            ("Ltd", "DAC"),
        ),
        Country(
            "GR",
            "Greece",
            "EUR",
            Decimal("24"),
            "de",
            ("dmy_slash",),
            (("105 63", "Athens"), ("546 24", "Thessaloniki"), ("262 21", "Patras")),
            ("Ermou", "Tsimiski", "Agiou Nikolaou"),
            ("S.A.", "Single Member P.C."),
        ),
        Country(
            "CH",
            "Switzerland",
            "CHF",
            Decimal("8.1"),
            "ch",
            ("dmy_dot",),
            (("8001", "Zürich"), ("3011", "Bern"), ("4051", "Basel")),
            ("Bahnhofstrasse", "Seestrasse"),
            ("AG", "GmbH"),
        ),
        Country(
            "GB",
            "United Kingdom",
            "GBP",
            Decimal("20"),
            "en",
            ("d_month_y", "dmy_slash"),
            (("EC1A 1BB", "London"), ("M1 1AE", "Manchester")),
            ("High Street", "Station Road"),
            ("Ltd", "LLP"),
        ),
    ]
}
EUR_COUNTRIES = ("DE", "AT", "NL", "BE", "LU", "IE", "GR")

_SYL_A = (
    "Vel",
    "Kor",
    "Tam",
    "Lun",
    "Bran",
    "Sor",
    "Fen",
    "Mir",
    "Dral",
    "Ost",
    "Wen",
    "Hal",
    "Quen",
    "Rav",
    "Til",
    "Ard",
    "Bel",
    "Cor",
    "Brück",
    "Eld",
)
_SYL_B = (
    "ora",
    "ex",
    "ava",
    "ion",
    "ent",
    "ika",
    "berg",
    "veld",
    "mark",
    "ridge",
    "stad",
    "wick",
    "holt",
    "via",
    "eno",
)
_SECTORS = {
    "Logistics": ("Pallet transport", "Warehouse storage, per pallet", "Express courier"),
    "Packaging": ("Corrugated boxes, 500 pcs", "Stretch film rolls", "Printed labels, 1,000 pcs"),
    "Software": ("Software licence, annual", "Support hours", "Cloud hosting, monthly"),
    "Engineering": ("Design review, hours", "Site inspection", "Technical drawings"),
    "Print": ("Printed brochures", "Business cards, 500 pcs", "Large-format posters"),
    "Facility Services": ("Office cleaning, monthly", "Window cleaning", "Waste collection"),
    "Translations": ("Translation, per page", "Proofreading, hours", "Certified copy"),
    "Catering": ("Lunch catering, per guest", "Coffee service", "Event staff, hours"),
    "Electrical": ("Electrical inspection", "Cable installation, metres", "Emergency call-out"),
    "Office Supplies": ("Copy paper, boxes", "Toner cartridges", "Desk chairs"),
}
_GR_NOUNS = ("Τυπογραφεία", "Μεταφορές", "Πληροφορική", "Συσκευασίες", "Τεχνική", "Ελαιουργία")
_GR_PLACES = ("Ολύμπου", "Νότου", "Κυκλάδων", "Πίνδου", "Ιονίου", "Μεσογείου", "Αιγαίου")
_GR_FORMS = ("Α.Ε.", "Ι.Κ.Ε.", "Ε.Π.Ε.")
_GR_STREETS = ("Οδός Ελιάς", "Οδός Πλατάνων", "Οδός Κύπρου", "Οδός Ανέμων")
_GR_CITIES = (("105 63", "Αθήνα"), ("546 24", "Θεσσαλονίκη"), ("262 21", "Πάτρα"))
_GR_ITEMS = (
    "Εκτύπωση φυλλαδίων",
    "Μεταφορά παλετών",
    "Υποστήριξη λογισμικού",
    "Συσκευασία προϊόντων",
    "Τεχνικός έλεγχος",
    "Ώρες συμβούλου",
)
_LAYOUTS = ("classic", "modern", "letter", "compact")
# Written after the rules baseline was frozen; used only in the eval set (see render_unseen.py).
UNSEEN_LAYOUTS = ("german", "dutch", "saas")
_UNSEEN_COUNTRIES = {"german": ("DE", "AT"), "dutch": ("NL", "BE")}
_UNSEEN_DATES = {"german": "dmy_dot", "dutch": "dmy_dash", "saas": "mon_d_y"}
DEV_SET = {"n": 30, "seed": 7}
EVAL_SET = {"n": 60, "seed": 2026, "unseen": True}
# The eval recipe with a new seed, written after the eval photo misses were seen: run each setting on it once.
HOLDOUT_SET = {"n": 60, "seed": 20261129, "unseen": True}


@dataclass(frozen=True)
class Party:
    name: str
    street: str
    city: str
    country: str
    vat_id: str


@dataclass(frozen=True)
class Item:
    description: str
    quantity: int
    unit_price: Decimal

    @property
    def total(self) -> Decimal:
        return (self.unit_price * self.quantity).quantize(CENT)


@dataclass(frozen=True)
class InvoiceSpec:
    id: str
    layout: str
    country: str
    seller: Party
    buyer: Party
    currency: str
    invoice_no: str
    invoice_date: date
    terms_days: int
    due_printed: bool
    delivery_date: date | None
    items: tuple[Item, ...]
    vat_rate: Decimal
    deposit: Decimal | None
    bank_name: str
    iban: str
    iban_lines: tuple[str, ...]
    bic: str | None
    second_account: tuple[str, str, str] | None  # (currency, iban, bic)
    second_first: bool
    holder_line: bool
    reference: str
    reference_style: str  # rf | invoice_number | explicit
    amount_style: str
    currency_display: str
    date_format: str
    tags: tuple[str, ...]

    @property
    def due_date(self) -> date:
        return self.invoice_date + timedelta(days=self.terms_days)

    @property
    def subtotal(self) -> Decimal:
        return sum((item.total for item in self.items), Decimal("0"))

    @property
    def vat(self) -> Decimal:
        return (self.subtotal * self.vat_rate / 100).quantize(CENT, ROUND_HALF_UP)

    @property
    def total(self) -> Decimal:
        return self.subtotal + self.vat

    @property
    def payable(self) -> Decimal:
        return self.total - (self.deposit or Decimal("0"))

    def label(self) -> dict:
        pay = self.currency == "EUR"
        return {
            "id": self.id,
            "file": f"{self.id}.pdf",
            "layout": self.layout,
            "tags": list(self.tags),
            "pay": pay,
            "refuse_reason": None if pay else f"currency {self.currency}: SEPA credit transfers are in euro",
            "fields": {
                "creditor_name": self.seller.name,
                "iban": self.iban,
                "bic": self.bic,
                "amount": str(self.payable),
                "currency": self.currency,
                "due_date": self.due_date.isoformat(),
                "reference": self.reference,
            },
        }


def _digits(rng: random.Random, n: int) -> str:
    return "".join(rng.choice(DIGITS) for _ in range(n))


def _letters(rng: random.Random, n: int) -> str:
    return "".join(rng.choice(UPPER) for _ in range(n))


def _account(rng: random.Random, country: str, short_bic: bool) -> tuple[str, str]:
    """A random IBAN with a valid checksum, and a BIC whose country matches it."""
    bank = _letters(rng, 4)
    bban = {
        "DE": lambda: _digits(rng, 18),
        "AT": lambda: _digits(rng, 16),
        "NL": lambda: bank + _digits(rng, 10),
        "BE": lambda: iban.belgian_bban(_digits(rng, 10)),
        "LU": lambda: _digits(rng, 16),
        "IE": lambda: bank + _digits(rng, 14),
        "GR": lambda: _digits(rng, 23),
        "CH": lambda: _digits(rng, 17),
        "GB": lambda: bank + _digits(rng, 14),
    }[country]()
    location = rng.choice(UPPER[2:]) + rng.choice(UPPER + DIGITS[2:])
    bic = f"{bank}{country}{location}" + ("" if short_bic else rng.choice(("XXX", "XXX", "XXX", "B12")))
    return iban.make(country, bban), bic


def _iban_lines(rng: random.Random, value: str, style: str) -> tuple[str, ...]:
    if style == "compact":
        return (value,)
    if style == "irregular":
        chunks, rest = [], value
        while rest:
            size = rng.choice((2, 3, 5, 6, 8))
            chunks.append(rest[:size])
            rest = rest[size:]
        return (" ".join(chunks),)
    grouped = iban.group(value)
    if style == "line_break":
        blocks = grouped.split(" ")
        cut = len(blocks) // 2
        return (" ".join(blocks[:cut]), " ".join(blocks[cut:]))
    return (grouped,)


def _seller(rng: random.Random, country: Country, greek: bool, no_legal_form: bool) -> tuple[Party, str]:
    if greek:
        name = f"{rng.choice(_GR_NOUNS)} {rng.choice(_GR_PLACES)} {rng.choice(_GR_FORMS)}"
        postcode, city = rng.choice(_GR_CITIES)
        street = f"{rng.choice(_GR_STREETS)} {rng.randint(1, 120)}"
        return Party(name, street, f"{postcode} {city}", "Ελλάδα", f"EL{_digits(rng, 9)}"), "Greek"
    sector = rng.choice(sorted(_SECTORS))
    word = rng.choice(_SYL_A) + rng.choice(_SYL_B)
    if no_legal_form:
        name = rng.choice((f"Studio {word}", f"{word} {sector}", f"{word} & Partners"))
    else:
        name = f"{word} {sector} {rng.choice(country.legal_forms)}"
    postcode, city = rng.choice(country.places)
    vat_id = {
        "AT": f"ATU{_digits(rng, 8)}",
        "NL": f"NL{_digits(rng, 9)}B01",
        "BE": f"BE0{_digits(rng, 9)}",
        "LU": f"LU{_digits(rng, 8)}",
        "IE": f"IE{_digits(rng, 7)}{_letters(rng, 1)}",
        "GR": f"EL{_digits(rng, 9)}",
        "CH": f"CHE-{_digits(rng, 3)}.{_digits(rng, 3)}.{_digits(rng, 3)} MWST",
    }.get(country.code, f"{country.code}{_digits(rng, 9)}")
    street = f"{rng.choice(country.streets)} {rng.randint(1, 120)}"
    return Party(name, street, f"{postcode} {city}", country.name, vat_id), sector


def _buyer(country: Country) -> Party:
    """The local entity of the paying group, so the seller's domestic VAT applies."""
    postcode, city = country.places[0]
    return Party(
        f"{OWN_GROUP} {country.legal_forms[0]}",
        f"{country.streets[-1]} 7",
        f"{postcode} {city}",
        country.name,
        f"{country.code if country.code != 'GR' else 'EL'}999999999",
    )


def _items(rng: random.Random, sector: str) -> tuple[Item, ...]:
    pool = _GR_ITEMS if sector == "Greek" else _SECTORS[sector]
    big = rng.random() < 0.7
    items = []
    for description in rng.sample(pool, rng.randint(1, min(3, len(pool)))):
        cents = rng.randint(20_000, 400_000) if big else rng.randint(450, 9_000)
        items.append(Item(description, rng.randint(1, 12), Decimal(cents) / 100))
    return tuple(items)


def _reference(rng: random.Random, style: str, invoice_no: str, greek: bool) -> str:
    if style == "rf":
        return rf.make(_digits(rng, rng.randint(8, 14)))
    if style == "invoice_number":
        return invoice_no
    if greek:
        return f"Τιμολόγιο {invoice_no}"
    return rng.choice(
        (
            f"CUST {_digits(rng, 4)} / {invoice_no}",
            f"PO-{_digits(rng, 5)}",
            f"{invoice_no}-{_letters(rng, 2)}",
        )
    )


def _plan(n: int, rng: random.Random, unseen: bool = False) -> tuple[dict[int, str], dict[int, set[str]]]:
    """Choose which invoice carries which hard case, with fixed counts per tag."""

    def scaled(count: int) -> int:
        return max(1, round(n * count / 60))

    order = list(range(n))
    rng.shuffle(order)
    greek = order[: scaled(5)]
    non_eur = order[scaled(5) : scaled(5) + scaled(4)]
    layouts = {i: "greek" for i in greek}
    others = [i for i in order if i not in layouts]
    cycle = _LAYOUTS + UNSEEN_LAYOUTS if unseen else _LAYOUTS
    for pos, i in enumerate(others):
        layout = cycle[pos % len(cycle)]
        if i in non_eur:  # CH for even i, GB for odd i (make_specs); no Dutch or German pound invoice
            if layout == "letter":
                layout = "classic"
            elif layout == "dutch" or (layout == "german" and i % 2):
                layout = "saas"
        layouts[i] = layout
    tags: dict[int, set[str]] = {i: set() for i in range(n)}
    for i in greek:
        tags[i].add("greek")
    for i in non_eur:
        tags[i].add("non_eur")
    for i in order:
        if layouts[i] in UNSEEN_LAYOUTS:
            tags[i].add("unseen_layout")

    def assign(tag: str, count: int, pool: list[int]) -> None:
        free = [
            i
            for i in pool
            if not tags[i] & {"iban_compact", "iban_irregular_spacing", "iban_line_break"}
            or not tag.startswith("iban_")
        ]
        for i in rng.sample(free, min(scaled(count), len(free))):
            tags[i].add(tag)

    everyone = list(range(n))
    latin_eur = [i for i in everyone if i not in greek and i not in non_eur]
    tabular = [i for i in everyone if layouts[i] in ("classic", "modern", "compact", *UNSEEN_LAYOUTS)]
    breaks = ("classic", "modern", "greek", "saas")
    assign("iban_line_break", 4, [i for i in everyone if layouts[i] in breaks])
    assign("iban_irregular_spacing", 6, everyone)
    assign("iban_compact", 8, everyone)
    assign("missing_bic", 6, everyone)
    assign("terms_only", 6, everyone)
    assign("balance_due", 4, everyone)
    assign("delivery_date", 6, tabular)
    assign("two_accounts", 4, [i for i in latin_eur if i in tabular and "iban_line_break" not in tags[i]])
    assign("no_legal_form", 4, latin_eur)
    assign("rf_reference", 12, latin_eur + non_eur)
    for i in greek[1:]:
        tags[i].add("rf_reference")
    assign(
        "reference_is_invoice_number", 8, [i for i in latin_eur + non_eur if "rf_reference" not in tags[i]]
    )
    return layouts, tags


def make_specs(n: int = 60, seed: int = 2026, unseen: bool = False) -> list[InvoiceSpec]:
    """The invoices for one corpus. unseen=False draws exactly what it drew before the unseen layouts."""
    layouts, plan = _plan(n, random.Random(seed), unseen)
    specs = []
    for i in range(n):
        rng = random.Random(f"{seed}-{i}")
        tags = plan[i]
        greek = "greek" in tags
        if greek:
            code = "GR"
        elif "non_eur" in tags:
            code = ("CH", "GB")[i % 2]
        else:
            code = rng.choice(_UNSEEN_COUNTRIES.get(layouts[i], EUR_COUNTRIES))
        country = COUNTRIES[code]
        seller, sector = _seller(rng, country, greek, "no_legal_form" in tags)
        number = rng.randint(17, 9_999)
        invoice_no = (
            f"ΤΠΥ-{number:04d}"
            if greek
            else rng.choice((f"INV-2026-{number:04d}", f"2026/{number:04d}", f"R{number:06d}"))
        )
        invoice_date = date(2026, 1, 2) + timedelta(days=rng.randint(0, 320))
        iban_style = next((t[5:] for t in sorted(tags) if t.startswith("iban_")), "grouped")
        iban_style = {"irregular_spacing": "irregular"}.get(iban_style, iban_style)
        account, bic = _account(rng, code, short_bic=rng.random() < 0.3)
        second = None
        if "two_accounts" in tags:
            other = rng.choice(("GB", "CH"))
            other_iban, other_bic = _account(rng, other, short_bic=False)
            second = (COUNTRIES[other].currency, other_iban, other_bic)
        style = (
            "rf"
            if "rf_reference" in tags
            else ("invoice_number" if "reference_is_invoice_number" in tags else "explicit")
        )
        items = _items(rng, sector)
        amount_style = (
            country.amount_style
            if (greek or rng.random() < 0.75)
            else ("en" if country.amount_style != "en" else "de")
        )
        if code == "CH":
            display = "code_before"
        elif code == "GB":
            display = "symbol_before"
        elif greek:
            display = "symbol_after"
        else:
            display = rng.choice(("code_before", "code_after", "symbol_before", "symbol_after"))
        spec = InvoiceSpec(
            id=f"inv-{i + 1:03d}",
            layout=layouts[i],
            country=code,
            seller=seller,
            buyer=_buyer(country),
            currency=country.currency,
            invoice_no=invoice_no,
            invoice_date=invoice_date,
            terms_days=rng.choice((14, 30, 30, 45, 60)),
            due_printed="terms_only" not in tags,
            delivery_date=invoice_date - timedelta(days=rng.randint(1, 10))
            if "delivery_date" in tags
            else None,
            items=items,
            vat_rate=country.vat_rate,
            deposit=None,
            bank_name=("Τράπεζα " + rng.choice(_GR_PLACES))
            if greek
            else f"{rng.choice(_SYL_A)}{rng.choice(_SYL_B)} Bank",
            iban=account,
            iban_lines=_iban_lines(rng, account, iban_style),
            bic=None if "missing_bic" in tags else bic,
            second_account=second,
            second_first=second is not None and rng.random() < 0.5,
            holder_line=rng.random() < 0.5,
            reference=_reference(rng, style, invoice_no, greek),
            reference_style=style,
            amount_style=amount_style,
            currency_display=display,
            date_format=_UNSEEN_DATES.get(layouts[i], rng.choice(country.date_formats)),
            tags=(),
        )
        if "balance_due" in tags:
            spec = _replace(spec, deposit=(spec.total * Decimal("0.3")).quantize(Decimal("1")))
        specs.append(_replace(spec, tags=tuple(sorted(tags | _derived_tags(spec)))))
    return specs


def _derived_tags(spec: InvoiceSpec) -> set[str]:
    tags = set()
    if spec.amount_style in ("de", "fr"):
        tags.add("decimal_comma")
    if spec.due_printed and spec.layout in ("modern", "compact"):
        tags.add("two_dates")  # invoice date and due date side by side on one row
    if any(ord(ch) > 127 for ch in spec.seller.name) and not any("Ͱ" <= ch <= "Ͽ" for ch in spec.seller.name):
        tags.add("accented_name")
    return tags


def _replace(spec: InvoiceSpec, **changes) -> InvoiceSpec:
    from dataclasses import replace

    return replace(spec, **changes)
