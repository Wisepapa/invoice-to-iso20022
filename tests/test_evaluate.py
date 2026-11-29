import json

import pytest

from invoice2iso.evaluate import (
    TrackRun,
    gate_check,
    gate_failures,
    outcomes,
    render_headline,
    render_split,
    same,
    score,
    wilson,
)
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


def _label(id_, pay=True, **fields):
    base = {**LABELS[0]["fields"], **fields}
    return {"id": id_, "tags": [], "pay": pay, "fields": base}


def test_outcomes_count_what_would_reach_the_bank():
    labels = [
        _label("right"),
        _label("wrong-date"),
        _label("wrong-amount"),
        _label("held-rf", reference="RF18539007547034"),
        _label("refused", pay=False, currency="USD"),
        _label("paid-usd", pay=False, currency="USD"),
    ]
    predictions = {
        "right": Extraction.from_dict(labels[0]["fields"]),
        "wrong-date": Extraction.from_dict({**labels[1]["fields"], "due_date": "2026-01-02"}),
        "wrong-amount": Extraction.from_dict({**labels[2]["fields"], "amount": "100.00"}),
        "held-rf": Extraction.from_dict({**labels[3]["fields"], "reference": "RF185390075470344"}),
        "refused": Extraction.from_dict(labels[4]["fields"]),
        "paid-usd": Extraction.from_dict({**labels[5]["fields"], "currency": "EUR"}),
    }
    result = outcomes(labels, predictions)
    assert result.paid_right == ["right"]
    assert result.paid_wrong == {"wrong-date": ["due_date"], "wrong-amount": ["amount"]}
    assert result.money_wrong == ["wrong-amount"]
    assert list(result.held) == ["held-rf"]
    assert result.refused_right == ["refused"]
    assert result.paid_not_euro == ["paid-usd"]


def test_held_splits_a_field_not_found_from_a_check_that_failed():
    labels = [_label("no-amount"), _label("bad-rf")]
    predictions = {
        "no-amount": Extraction(**{**LABELS[0]["fields"], "amount": None}),
        "bad-rf": Extraction(**{**LABELS[0]["fields"], "reference": "RF185390075470344"}),
    }
    result = outcomes(labels, predictions)
    assert result.held_not_found == ["no-amount"]
    assert result.held_check_failed == ["bad-rf"]


def test_gate_reads_the_floor_of_its_own_corpus():
    doc = {"eval": {"rules": {"iban": 59}}, "dev": {"rules": {"iban": 30}}}
    assert gate_check(doc, "dev", {"rules": {"iban": 30}}) == []
    assert gate_check(doc, "eval", {"rules": {"iban": 58}}) == ["rules iban: 58 < baseline 59"]


def test_a_gate_with_nothing_to_compare_fails():
    # A gate that passes because it found no baseline is the bug it exists to catch.
    assert gate_check({"dev": {"rules": {"iban": 30}}}, "eval", {"rules": {"iban": 60}}) == [
        "no baseline for the eval set: run with --update-baseline first"
    ]


def test_wilson_range_matches_the_published_formula():
    low, high = wilson(57, 60)
    assert (round(100 * low), round(100 * high)) == (86, 98)
    assert wilson(60, 60)[1] == pytest.approx(1.0) and round(100 * wilson(60, 60)[0]) == 94
    assert wilson(0, 60)[0] == 0.0 and round(100 * wilson(0, 60)[1]) == 6
    assert wilson(0, 0) == (0.0, 1.0)


def test_headline_cells_carry_ranges_and_rules_is_na_on_images():
    labels = [LABELS[0]] * 3
    ok = Extraction.from_dict(LABELS[0]["fields"])
    runs = [
        TrackRun("rules", "text", "rules", score("rules", labels, dict.fromkeys("abc", ok)), {}),
        TrackRun("claude-cli", "text", "claude-cli (m)", score("claude-cli", labels, {}), {}),
        TrackRun("claude-cli", "scan", "claude-cli (m)", score("claude-cli", labels, {}), {}),
    ]
    table = render_headline(runs[:2], runs[2:], ["rules", "claude-cli"], {"rules": "rules"})
    rows = {line.split("|")[1].strip(): line for line in table.splitlines()}
    assert "n/a" in rows["Scan (150 dpi grey, JPEG)"]
    assert "**0/3 (0-56%)**" in rows["Scan (150 dpi grey, JPEG)"]
    assert "| - |" in rows["Photo (120 dpi colour, skewed)"] + "|"
