"""Fetch the EPC files the validator and the lifecycle demo need into vendor/ (git-ignored).

The XSDs are the EPC's SEPA "Technical Validation Subsets" of the ISO 20022 schemas. They are
downloaded, never committed, until the terms for redistributing them are settled
(docs/2026-11-27-standards-sources.md, section 5).

    python scripts/setup.py
"""

from __future__ import annotations

import io
import sys
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VENDOR = ROOT / "vendor" / "epc"
EPC = "https://www.europeanpaymentscouncil.eu/sites/default/files"
SOURCES = {
    # SCT Customer-to-PSP IG 2025 V1.0 (EPC132-08): pain.001.001.09, pain.002.001.10
    "c2psp": f"{EPC}/kb/file/2024-11/EPC132-08%20SCT%20C2PSP%20IG%202025%20V1.0%20XSD.zip",
    # SCT Inter-PSP IG 2025 V1.0 (EPC115-06): pacs.008, pacs.002, pacs.004, camt.056, camt.029
    "interpsp": f"{EPC}/kb/file/2025-01/EPC115-06%20SCT%20Inter-PSP%20IG%202025%20V1.0%20XSD_0.zip",
}
CONVERSION_TABLE = (
    f"{EPC}/KB/files/EPC217-08-SEPA-Conversion-Table.xls"  # optional, for scripts/check_epc217.py
)


def _get(url: str) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": "invoice2iso-setup"})
    with urllib.request.urlopen(request, timeout=60) as response:
        return response.read()


def main() -> int:
    for name, url in SOURCES.items():
        target = VENDOR / name
        if target.exists() and any(target.glob("*.xsd")):
            print(f"{name}: already in {target.relative_to(ROOT)}")
            continue
        target.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(io.BytesIO(_get(url))) as archive:
            members = [m for m in archive.namelist() if m.endswith(".xsd")]
            for member in members:
                (target / Path(member).name).write_bytes(archive.read(member))
        print(f"{name}: {len(members)} XSDs into {target.relative_to(ROOT)}")
    table = VENDOR / "EPC217-08-SEPA-Conversion-Table.xls"
    if not table.exists():
        table.write_bytes(_get(CONVERSION_TABLE))
        print(f"EPC217-08 conversion table into {table.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
