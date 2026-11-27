"""A pain.001 to feed the interbank messages: six invented creditors, the third printed no BIC."""

from datetime import date, datetime

from invoice2iso.fields import Extraction
from invoice2iso.sepa.pain001 import DEMO_DEBTOR, build, transfer_from

CREATED = datetime(2026, 11, 27, 9, 30)
DEBTOR_BIC = "HALCNL2U"
IBAN = "GR36 9990 0010 0000 0001 2300 695"
# (invoice id, creditor, BIC or None, amount, reference)
ROWS = [
    ("inv-001", "Atlas Optics S.A.", "ZYXWGRA1", "1234.56", "RF18 5390 0754 7034"),
    ("inv-002", "Borealis Paper Oy", "ZYXWGRB2", "250.00", "INV-2026/0042"),
    ("inv-003", "Cobalt Tools GmbH", None, "99.99", None),
    ("inv-004", "Delta Freight S.L.", "ZYXWGRD4", "18.40", "Order 7"),
    ("inv-005", "Ember Print B.V.", "ZYXWGRE5", "7500.00", None),
    ("inv-006", "Fjord Marine AS", "ZYXWGRF6", "42.00", None),
]


def pain001(rows=ROWS, due: str = "2026-11-30") -> bytes:
    transfers = [
        transfer_from(
            Extraction(
                creditor_name=name,
                iban=IBAN,
                bic=bic,
                amount=amount,
                currency="EUR",
                due_date=due,
                reference=ref,
            ),
            invoice_id,
        )
        for invoice_id, name, bic, amount, ref in rows
    ]
    return build(transfers, DEMO_DEBTOR, "HALC-20261127-001", CREATED, date(2026, 11, 27))
