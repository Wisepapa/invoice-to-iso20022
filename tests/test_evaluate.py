import json

import pytest

from invoice2iso.evaluate import gate_failures, render_split, same, score
from invoice2iso.fields import Extraction


@pytest.mark.parametrize(
    ("field", "expected", "predicted", "match"),
    [
        ("iban", "DE89370400440532013000", "DE89 3704 0044 0532 0130 00", True),
        ("bic", "COBADEFFXXX", "COBADEFF", True),  # 8 and 11 characters name the same institution
        ("bic", "COBADEFFXXX", "COBADEFF123", False),
        ("bic", None, None, True),  # missing BIC predicted as missing
        ("bic", None, "COBADEFFXXX", False),  # an invented BIC is wrong
        ("amount", "1234.50", "1234.5", True),
        ("amount", "1234.50", "1.234,50", False),  # the backend must normalise, not the scorer
        ("currency", "EUR", "eur", True),
        ("due_date", "2026-03-15", "2026-03-15", True),
        ("due_date", "2026-03-15", "15.03.2026", False),
        ("creditor_name", "Velora  Logistics GmbH", "velora logistics gmbh", True),
        ("creditor_name", "Τεχνική Μεσογείου Α.Ε.", "Techniki Mesogeiou A.E.", False),  # as printed
        ("reference", "RF18539007547034", "RF18 5390 0754 7034", True),
        ("reference", "INV-2026-0042", "INV-2026-0043", False),
    ],
)
def test_same(field, expected, predicted, match):
    assert same(field, expected, predicted) is match


LABELS = [
    {
        "id": "a",
        "tags": ["greek"],
        "pay": True,
        "fields": {
            "creditor_name": "A",
            "iban": "DE89370400440532013000",
            "bic": None,
            "amount": "10.00",
            "currency": "EUR",
            "due_date": "2026-01-01",
            "reference": "X",
        },
    },
    {
        "id": "b",
        "tags": ["non_eur"],
        "pay": False,
        "fields": {
            "creditor_name": "B",
            "iban": "CH9300762011623852957",
            "bic": None,
            "amount": "5.00",
            "currency": "CHF",
            "due_date": "2026-01-02",
            "reference": "Y",
        },
    },
]


def test_score_counts_fields_documents_and_the_pay_decision():
    predictions = {
        "a": Extraction.from_dict(LABELS[0]["fields"]),
        "b": Extraction.from_dict({**LABELS[1]["fields"], "amount": "6.00"}),
    }
    result = score("rules", LABELS, predictions)
    assert result.correct["amount"] == 1
    assert result.correct["iban"] == 2
    assert result.all_fields == 1
    assert result.decisions == 2
    assert result.by_tag == {"greek": (1, 1), "non_eur": (0, 1)}
    assert result.misses == [("b", "amount", "5.00", "6.00")]


def test_a_missing_prediction_scores_zero():
    result = score("claude-cli", LABELS, {"a": Extraction.from_dict(LABELS[0]["fields"])})
    assert result.missing == ["b"]
    assert result.correct["iban"] == 1


def test_gate_fails_when_any_field_drops():
    baseline = {"rules": {"iban": 60, "amount": 58}}
    assert gate_failures(baseline, {"rules": {"iban": 60, "amount": 59}}) == []
    assert gate_failures(baseline, {"rules": {"iban": 59, "amount": 60}}) == ["rules iban: 59 < baseline 60"]


def test_gate_ignores_backends_without_a_baseline():
    assert gate_failures({}, {"anthropic": {"iban": 1}}) == []


def test_results_are_json_serialisable():
    result = score("rules", LABELS, {"a": Extraction.from_dict(LABELS[0]["fields"])})
    json.dumps(result.as_dict())


def test_split_table_scores_seen_and_unseen_layouts_apart():
    labels = [LABELS[0], {**LABELS[1], "tags": ["non_eur", "unseen_layout"]}]
    predictions = {
        "a": Extraction.from_dict(LABELS[0]["fields"]),
        "b": Extraction.from_dict({**LABELS[1]["fields"], "amount": "6.00"}),
    }
    table = render_split({"rules": predictions}, labels, {"rules": "rules"})
    assert "| Field | rules: seen layouts (1) | rules: unseen layouts (1) |" in table
    assert "| Amount | 1/1 (100%) | 0/1 (0%) |" in table
    assert "| IBAN | 1/1 (100%) | 1/1 (100%) |" in table


def test_no_split_table_without_unseen_layouts():
    assert render_split({"rules": {}}, LABELS, {"rules": "rules"}) is None
