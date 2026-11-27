"""XSD validation against the EPC's SEPA schemas, which `python scripts/setup.py` downloads into vendor/."""

from __future__ import annotations

from functools import cache
from pathlib import Path

from lxml import etree

VENDOR = Path(__file__).resolve().parents[3] / "vendor" / "epc"
C2P, IPSP = "c2psp/EPC132-08_2025_V1.0_", "interpsp/EPC115-06_2025_V1.0_"
FILES = {
    "pain.001.001.09": C2P + "pain.001.001.09.xsd",
    "pain.002.001.10": C2P + "pain.002.001.10.xsd",
    "pacs.008.001.08": IPSP + "pacs.008.001.08.xsd",
    "pacs.002.001.10": IPSP + "pacs.002.001.10.xsd",
    "pacs.004.001.09": IPSP + "pacs.004.001.09_Return.xsd",
    "pacs.004.001.09/recall": IPSP + "pacs.004.001.09_PosReRecall.xsd",
    "camt.056.001.08": IPSP + "camt.056.001.08_Recall.xsd",
    "camt.029.001.09": IPSP + "camt.029.001.09_NegReCall.xsd",
}


def available(message: str) -> bool:
    return (VENDOR / FILES[message]).exists()


@cache
def _schema(message: str) -> etree.XMLSchema:
    path = VENDOR / FILES[message]
    if not path.exists():
        raise FileNotFoundError(f"{path.name} not found: run python scripts/setup.py")
    return etree.XMLSchema(etree.parse(str(path)))


def errors(xml: bytes, message: str) -> list[str]:
    """Every schema error, as 'line N: message'. An empty list means the file is valid."""
    schema = _schema(message)
    schema.validate(etree.fromstring(xml))
    return [f"line {e.line}: {e.message}" for e in schema.error_log]
