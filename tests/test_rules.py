"""The rules baseline on each hard case, one hand-made document per case."""

from docs import make_doc
from invoice2iso.extract.rules import RulesBackend

RULES = RulesBackend()


def extract(*rows):
    return RULES.extract(make_doc(*rows), doc_id="test")


HEADER = [("Velora Logistics GmbH", 15, True), ("INVOICE", 18, True)]
BUYER = [["Bill to"], ["Halcyon Instruments GmbH"], ["Am Kanal 7"]]


def test_iban_with_irregular_spacing():
    result = extract(HEADER, ["IBAN", "DE89  370 400 44 0532 013000"], ["BIC", "COBADEFFXXX"])
    assert result.iban == "DE89370400440532013000"


def test_iban_split_over_two_lines():
    result = extract(HEADER, ["IBAN", "GR16 0110 1250 0000"], ["", "0001 2300 695"], ["BIC", "ETHNGRAA"])
    assert result.iban == "GR1601101250000000012300695"
    assert result.bic == "ETHNGRAA"


def test_iban_followed_by_bic_on_the_same_line():
    result = extract(HEADER, ["Pay by bank transfer: IBAN NL91ABNA0417164300, BIC ABNANL2A"])
    assert result.iban == "NL91ABNA0417164300"
    assert result.bic == "ABNANL2A"


def test_picks_the_eur_account_when_two_are_printed():
    result = extract(
        HEADER,
        [("GBP account", 9.5, True)],
        ["IBAN", "GB82 WEST 1234 5698 7654 32"],
        ["BIC", "WESTGB2LXXX"],
        [("EUR account", 9.5, True)],
        ["IBAN", "DE89 3704 0044 0532 0130 00"],
        ["BIC", "COBADEFFXXX"],
    )
    assert result.iban == "DE89370400440532013000"
    assert result.bic == "COBADEFFXXX"


def test_missing_bic_is_none():
    result = extract(HEADER, ["IBAN", "DE89 3704 0044 0532 0130 00"], ["Payment reference: PO-12345"])
    assert result.bic is None


def test_decimal_comma_amount():
    result = extract(HEADER, ["Subtotal", "1.037,44 €"], ["VAT 19%", "197,11 €"], ["Total", "1.234,55 €"])
    assert result.amount == "1234.55"
    assert result.currency == "EUR"


def test_balance_due_beats_total():
    result = extract(
        HEADER, ["Total", "EUR 1,000.00"], ["Deposit received", "-EUR 300.00"], ["Balance due", "EUR 700.00"]
    )
    assert result.amount == "700.00"


def test_several_amounts_on_one_line():
    result = extract(HEADER, ["Net EUR 1.000,00 | VAT 19% EUR 190,00 | Total EUR 1.190,00"])
    assert result.amount == "1190.00"


def test_due_date_beats_invoice_date_on_the_same_line():
    result = extract(HEADER, ["Date: 05.03.2026    Due: 04.04.2026"])
    assert result.due_date == "2026-04-04"


def test_due_date_below_its_label_in_a_table():
    result = extract(
        HEADER, ["Invoice no.", "Invoice date", "Due date"], ["INV-1", "05/03/2026", "04/04/2026"]
    )
    assert result.due_date == "2026-04-04"


def test_due_date_from_payment_terms_only():
    result = extract(HEADER, ["Invoice date: 15 March 2026"], ["Payment terms: 30 days net"])
    assert result.due_date == "2026-04-14"


def test_due_date_in_a_sentence():
    result = extract(HEADER, ["Gent, 10.06.2026"], ["Please transfer EUR 13,381.58 by 24.06.2026,"])
    assert result.due_date == "2026-06-24"


def test_non_eur_currency_and_swiss_amount():
    result = extract(HEADER, ["Total", "CHF 1'234.50"])
    assert (result.amount, result.currency) == ("1234.50", "CHF")


def test_greek_labels_and_name():
    result = extract(
        [("Τεχνική Μεσογείου Α.Ε.", 15, True), ("ΤΙΜΟΛΟΓΙΟ ΠΑΡΟΧΗΣ ΥΠΗΡΕΣΙΩΝ", 13, True)],
        ["Ημερομηνία λήξης: 02/09/2026"],
        ["Γενικό σύνολο", "43.115,69 €"],
        ["Κωδικός πληρωμής: RF97 5710 1419 4747"],
    )
    assert result.creditor_name == "Τεχνική Μεσογείου Α.Ε."
    assert result.due_date == "2026-09-02"
    assert result.amount == "43115.69"
    assert result.reference == "RF97571014194747"


def test_rf_reference_is_compacted():
    result = extract(HEADER, ["Payment reference: RF18 5390 0754 7034"])
    assert result.reference == "RF18539007547034"


def test_invoice_number_as_reference():
    result = extract(
        HEADER, ["Invoice no.: R006034"], ["Please quote the invoice number as payment reference."]
    )
    assert result.reference == "R006034"


def test_the_buyer_is_never_the_creditor():
    result = extract(*BUYER, [("Velora Logistics GmbH", 9.5, True)])
    assert result.creditor_name == "Velora Logistics GmbH"


def test_seller_without_legal_form_is_the_largest_heading():
    result = extract([("Studio Lunavera", 15, True), ("INVOICE", 18, True)], *BUYER)
    assert result.creditor_name == "Studio Lunavera"


def test_account_holder_line_wins():
    result = extract(HEADER, ["Account holder: Velora Logistics GmbH & Co. KG"])
    assert result.creditor_name == "Velora Logistics GmbH & Co. KG"
