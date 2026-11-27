"""The pay and validate commands, end to end on the committed invoices."""

import subprocess
from pathlib import Path

import pytest
from lxml import etree

from invoice2iso import cli
from invoice2iso.sepa import rules, schema
from invoice2iso.sepa.pain001 import NS

ROOT = Path(__file__).resolve().parents[1]
DEV, EVAL = ROOT / "data" / "dev", ROOT / "data" / "eval"
XSD = schema.available("pain.001.001.09")


def pay(*args: str) -> int:
    return cli.main(["pay", *args, "--msg-id", "TEST-20261127-1"])


def transactions(path: Path) -> list[str]:
    tree = etree.parse(str(path))
    return [e.text for e in tree.iter(f"{{{NS}}}EndToEndId")]


def test_pay_writes_one_valid_file_and_refuses_what_is_not_euro(tmp_path, capsys):
    out = tmp_path / "pain.001.xml"
    assert pay(str(DEV), "--backend", "rules", "--out", str(out)) == 0
    printed = capsys.readouterr().out
    assert "Paid: 28 transfers" in printed
    assert "Refused, not euro (2)" in printed and "inv-016" in printed and "inv-030" in printed
    assert "Held for review: none" in printed
    assert "0 findings" in printed
    assert len(transactions(out)) == 28
    assert rules.validate(out.read_bytes(), schema_check=XSD) == []


def test_pay_holds_what_it_cannot_read_and_pays_the_rest(tmp_path, capsys):
    out = tmp_path / "pain.001.xml"
    assert pay(str(EVAL / "inv-006.pdf"), str(DEV / "inv-001.pdf"), "--out", str(out)) == 0
    printed = capsys.readouterr().out
    assert "Paid: 1 transfer," in printed
    assert "Held for review (1)" in printed and "inv-006: no IBAN" in printed
    assert transactions(out) == ["inv-001"]


def test_pay_replays_recorded_model_outputs_without_calling_the_model(tmp_path, capsys, monkeypatch):
    def no_model(*args, **kwargs):
        raise AssertionError("the model was called")

    monkeypatch.setattr(subprocess, "run", no_model)
    out = tmp_path / "pain.001.xml"
    invoices = [str(EVAL / "inv-005.pdf"), str(EVAL / "inv-001.pdf")]
    assert pay(*invoices, "--backend", "claude-cli", "--recorded", "--out", str(out)) == 0
    printed = capsys.readouterr().out
    # The recorded Haiku run added a digit inside inv-005's RF reference; its check digits catch it.
    assert "inv-005: reference RF384471294485 fails the ISO 11649 check" in printed
    assert transactions(out) == ["inv-001"]


def test_pay_says_when_an_invoice_has_no_recording(tmp_path, capsys):
    stray = tmp_path / "inv-999.pdf"
    stray.write_bytes(b"%PDF-1.4\n")
    assert pay(str(stray), "--backend", "claude-cli", "--recorded", "--out", str(tmp_path / "x.xml")) == 2
    assert "no recorded claude-cli output for inv-999" in capsys.readouterr().out


def test_pay_writes_nothing_when_nothing_can_be_paid(tmp_path, capsys):
    out = tmp_path / "pain.001.xml"
    assert pay(str(DEV / "inv-016.pdf"), "--out", str(out)) == 1
    assert "Nothing to pay" in capsys.readouterr().out
    assert not out.exists()


def test_validate_prints_each_finding_with_its_rule_place_and_source(tmp_path, capsys):
    good = tmp_path / "good.xml"
    pay(str(DEV / "inv-001.pdf"), "--out", str(good))
    capsys.readouterr()
    assert cli.main(["validate", str(good)]) == 0
    assert "0 findings" in capsys.readouterr().out

    bad = tmp_path / "bad.xml"
    bad.write_bytes(good.read_bytes().replace(b'Ccy="EUR"', b'Ccy="USD"'))
    assert cli.main(["validate", str(bad)]) == 1
    printed = capsys.readouterr().out
    assert "euro" in printed and "IG 2.95" in printed
    assert "CstmrCdtTrfInitn/PmtInf/CdtTrfTxInf/Amt/InstdAmt" in printed
    assert "1 finding" in printed


@pytest.mark.skipif(not XSD, reason="run python scripts/setup.py")
def test_validate_reports_schema_errors_by_line(tmp_path, capsys):
    good = tmp_path / "good.xml"
    pay(str(DEV / "inv-001.pdf"), "--out", str(good))
    capsys.readouterr()
    bad = tmp_path / "bad.xml"
    bad.write_bytes(good.read_bytes().replace(b"<PmtMtd>TRF</PmtMtd>", b"<PmtMtd>CHK</PmtMtd>"))
    assert cli.main(["validate", str(bad)]) == 1
    printed = capsys.readouterr().out
    assert "xsd" in printed and "line " in printed and "EPC132-08 XSD" in printed
