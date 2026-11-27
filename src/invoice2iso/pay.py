"""Invoices in, one pain.001 out. What cannot be paid is held or refused, with its reasons."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path

from invoice2iso.fields import Extraction
from invoice2iso.sepa.pain001 import Debtor, NotPayable, Transfer, build, transfer_from


@dataclass
class Run:
    transfers: list[Transfer] = field(default_factory=list)
    held: dict[str, list[str]] = field(default_factory=dict)
    refused: dict[str, list[str]] = field(default_factory=dict)
    xml: bytes | None = None


def invoices(paths: list[str]) -> list[Path]:
    """PDF files as given, and every PDF in a folder given."""
    found: list[Path] = []
    for path in map(Path, paths):
        found += sorted(path.glob("*.pdf")) if path.is_dir() else [path]
    return found


def pay(
    pdfs: list[Path],
    extract: Callable[[Path], Extraction],
    debtor: Debtor,
    msg_id: str,
    created: datetime,
    today: date,
) -> Run:
    run = Run()
    for pdf in pdfs:
        try:
            run.transfers.append(transfer_from(extract(pdf), pdf.stem))
        except NotPayable as no:
            (run.refused if no.not_euro else run.held)[pdf.stem] = no.reasons
    if run.transfers:
        run.xml = build(run.transfers, debtor, msg_id, created, today)
    return run
