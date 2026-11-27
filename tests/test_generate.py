import json
import re
from collections import Counter
from decimal import Decimal
from pathlib import Path

import pytest

from invoice2iso import iban, rf
from invoice2iso.generate import synth
from invoice2iso.generate.corpus import write_corpus
from invoice2iso.pdftext import read_pdf

SPECS = synth.make_specs(**synth.EVAL_SET)
LABELS = [s.label() for s in SPECS]
DEV_LABELS = Path(__file__).resolve().parents[1] / "data" / "dev" / "labels.jsonl"

# Each hard case the brief names, with the least number of invoices that carry it.
MINIMUM_PER_TAG = {
    "iban_irregular_spacing": 5,
    "iban_line_break": 3,
    "iban_compact": 5,
    "decimal_comma": 15,
    "two_dates": 8,
    "delivery_date": 4,
    "terms_only": 4,
    "missing_bic": 5,
    "non_eur": 3,
    "greek": 4,
    "two_accounts": 3,
    "balance_due": 3,
    "rf_reference": 8,
    "reference_is_invoice_number": 5,
    "no_legal_form": 3,
    "unseen_layout": 18,
}


def test_sixty_invoices_with_unique_ids():
    assert len(SPECS) == 60
    assert len({s.id for s in SPECS}) == 60


def test_same_seed_same_labels():
    again = [s.label() for s in synth.make_specs(**synth.EVAL_SET)]
    assert again == LABELS


def test_other_seed_other_labels():
    assert [s.label() for s in synth.make_specs(n=60, seed=7)] != LABELS


@pytest.mark.parametrize(("tag", "minimum"), MINIMUM_PER_TAG.items())
def test_every_hard_case_is_covered(tag, minimum):
    counts = Counter(t for label in LABELS for t in label["tags"])
    assert counts[tag] >= minimum, f"{tag}: {counts[tag]} invoices"


def test_every_iban_has_a_valid_checksum():
    for spec in SPECS:
        assert iban.is_valid(spec.iban), spec.id
        if spec.second_account:
            assert iban.is_valid(spec.second_account[1]), spec.id


def test_bic_shape_and_country_match_the_iban():
    for label in LABELS:
        bic = label["fields"]["bic"]
        if bic is None:
            assert "missing_bic" in label["tags"]
            continue
        assert re.fullmatch(r"[A-Z]{6}[A-Z0-9]{2}([A-Z0-9]{3})?", bic)
        assert bic[4:6] == label["fields"]["iban"][:2]


def test_rf_references_are_valid():
    for label in LABELS:
        if "rf_reference" in label["tags"]:
            assert rf.is_valid(label["fields"]["reference"])


def test_non_eur_invoices_must_be_refused():
    for label in LABELS:
        is_eur = label["fields"]["currency"] == "EUR"
        assert label["pay"] is is_eur
        assert ("non_eur" in label["tags"]) is not is_eur


def test_greek_invoices_carry_greek_names():
    greek = [label for label in LABELS if "greek" in label["tags"]]
    for label in greek:
        assert re.search(r"[Ͱ-Ͽ]", label["fields"]["creditor_name"])


def test_amount_is_what_is_still_owed():
    for spec in SPECS:
        expected = spec.total - (spec.deposit or Decimal("0"))
        assert Decimal(spec.label()["fields"]["amount"]) == expected
        assert spec.total == spec.subtotal + spec.vat


def test_due_date_is_after_the_invoice_date():
    for spec in SPECS:
        assert spec.due_date > spec.invoice_date


def test_labels_are_written_next_to_the_pdfs(tmp_path):
    write_corpus(SPECS[:3], tmp_path)
    lines = (tmp_path / "labels.jsonl").read_text(encoding="utf-8").splitlines()
    assert [json.loads(line) for line in lines] == LABELS[:3]
    assert all((tmp_path / label["file"]).exists() for label in LABELS[:3])


def _pick(tag):
    return next(s for s in SPECS if tag in s.label()["tags"])


@pytest.mark.parametrize("tag", ["greek", "iban_line_break", "two_accounts", "non_eur", "terms_only"])
def test_printed_pdf_holds_the_ground_truth(tmp_path, tag):
    spec = _pick(tag)
    write_corpus([spec], tmp_path)
    text = read_pdf(tmp_path / spec.label()["file"]).text
    fields = spec.label()["fields"]
    assert fields["creditor_name"] in text
    assert all(line in text for line in spec.iban_lines)
    assert iban.compact("".join(spec.iban_lines)) == fields["iban"]
    if fields["bic"]:
        assert fields["bic"] in text
    assert spec.invoice_no in text


def test_dev_set_is_unchanged_by_the_unseen_layouts():
    committed = [json.loads(line) for line in DEV_LABELS.read_text(encoding="utf-8").splitlines()]
    assert [s.label() for s in synth.make_specs(**synth.DEV_SET)] == committed


def test_unseen_layouts_appear_only_in_the_eval_set():
    dev = synth.make_specs(**synth.DEV_SET)
    assert not {s.layout for s in dev} & set(synth.UNSEEN_LAYOUTS)
    counts = Counter(s.layout for s in SPECS)
    for layout in synth.UNSEEN_LAYOUTS:
        assert counts[layout] >= 6, f"{layout}: {counts[layout]}"
    for spec in SPECS:
        assert ("unseen_layout" in spec.tags) is (spec.layout in synth.UNSEEN_LAYOUTS)


def test_unseen_layouts_match_their_country():
    for spec in SPECS:
        if spec.layout == "german":
            assert spec.country in ("DE", "AT", "CH"), spec.id
        if spec.layout == "dutch":
            assert spec.country in ("NL", "BE"), spec.id


@pytest.mark.parametrize("layout", synth.UNSEEN_LAYOUTS)
def test_unseen_layout_pdf_holds_the_ground_truth(tmp_path, layout):
    for spec in [s for s in SPECS if s.layout == layout]:
        write_corpus([spec], tmp_path)
        text = read_pdf(tmp_path / spec.label()["file"]).text
        fields = spec.label()["fields"]
        assert fields["creditor_name"] in text, spec.id
        assert all(line in text for line in spec.iban_lines), spec.id
        assert iban.compact("".join(spec.iban_lines)) == fields["iban"], spec.id
        if fields["bic"]:
            assert fields["bic"] in text, spec.id
        assert spec.invoice_no in text, spec.id
