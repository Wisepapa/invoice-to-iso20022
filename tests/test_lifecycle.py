"""The lifecycle story: files written, each step's code with its meaning, every file valid."""

import pytest
from lxml import etree

from invoice2iso import cli, lifecycle
from invoice2iso.sepa import schema
from sepa_fixtures import CREATED, ROWS, pain001

XSD = all(
    schema.available(m)
    for m in (
        "pacs.008.001.08",
        "pacs.002.001.10",
        "pacs.004.001.09",
        "pacs.004.001.09/recall",
        "camt.056.001.08",
        "camt.029.001.09",
    )
)


def test_the_story_has_seven_steps_in_order():
    steps = lifecycle.run(pain001(), CREATED)
    assert [s.kind for s in steps] == [
        "pacs.008",
        "pacs.002",
        "pacs.004",
        "camt.056",
        "camt.029",
        "camt.056",
        "pacs.004",
    ]
    assert [s.code for s in steps] == [None, "CNOR", "AC04", "DUPL", "CUST", "TECH", "FOCR"]
    # tx1 settles; tx2..tx5 are the next four with a BIC (inv-003 has none, so it is not in the pacs.008)
    assert [s.end_to_end_id for s in steps] == [
        "inv-001",
        "inv-002",
        "inv-004",
        "inv-005",
        "inv-005",
        "inv-006",
        "inv-006",
    ]
    assert [s.file for s in steps][:2] == ["01-pacs.008.xml", "02-pacs.002-reject.xml"]


def test_fewer_than_five_transactions_run_as_many_steps_as_there_are():
    steps = lifecycle.run(pain001(rows=ROWS[:2]), CREATED)
    assert [s.kind for s in steps] == ["pacs.008", "pacs.002"]
    assert steps[0].skipped_story == ["tx3 returned (AC04)", "tx4 recalled (DUPL)", "tx5 recalled (TECH)"]


@pytest.mark.skipif(not XSD, reason="run python scripts/setup.py")
def test_every_message_validates():
    for step in lifecycle.run(pain001(), CREATED):
        assert step.errors == [], step.file


def test_every_r_step_has_a_deadline_line():
    steps = lifecycle.run(pain001(), CREATED)
    assert steps[0].limit is None
    assert all(s.limit and "Banking Business Day" in s.limit for s in steps[1:])
    assert "2026-11-30" in steps[1].limit  # reject: next BBD after Friday 27 Nov
    assert "2026-12-03" in steps[2].limit  # return: 3 BBD after Monday 30 Nov


def test_the_command_writes_the_files_and_prints_each_code_with_its_meaning(tmp_path, capsys):
    source = tmp_path / "pain.001.xml"
    source.write_bytes(pain001())
    out = tmp_path / "lifecycle"
    assert cli.main(["lifecycle", str(source), "--out", str(out)]) == 0
    printed = capsys.readouterr().out
    names = sorted(p.name for p in out.iterdir())
    assert len(names) == 7 and names[0] == "01-pacs.008.xml"
    for code, words in (
        ("CNOR", "Creditor PSP is not registered under this BIC in the CSM"),
        ("AC04", "Account closed"),
        ("DUPL", "Payment is a duplicate of another payment"),
        ("CUST", "customer decision"),
        ("TECH", "technical problems"),
        ("FOCR", "Return following a cancellation request"),
    ):
        assert code in printed and words in printed
    assert printed.count("XSD: valid") == (7 if XSD else 0)
    for p in out.iterdir():
        etree.parse(str(p))


def test_the_command_says_so_when_the_pain001_has_no_bic(tmp_path, capsys):
    source = tmp_path / "pain.001.xml"
    source.write_bytes(pain001(rows=[r for r in ROWS if r[2] is None]))
    assert cli.main(["lifecycle", str(source), "--out", str(tmp_path / "o")]) == 1
    assert "BIC" in capsys.readouterr().out
