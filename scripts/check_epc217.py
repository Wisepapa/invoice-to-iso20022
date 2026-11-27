"""Compare invoice2iso.sepa.charset.to_latin with every row of the EPC217-08 conversion table.

Needs the table from `python scripts/setup.py` and the xlrd package (not a project dependency):

    pip install xlrd && python scripts/check_epc217.py
"""

from __future__ import annotations

import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from invoice2iso.sepa.charset import to_latin  # noqa: E402

TABLE = ROOT / "vendor" / "epc" / "EPC217-08-SEPA-Conversion-Table.xls"
SENDER_RULE = {"@": "(at)", "&": "+"}  # EPC217-08 s.6.2 overrides the table's '.' and 'N/A' for these


def rows():
    import xlrd

    sheet = xlrd.open_workbook(str(TABLE)).sheet_by_index(0)
    for r in range(sheet.nrows):
        code, basic = str(sheet.cell_value(r, 2)).strip(), str(sheet.cell_value(r, 3)).strip()
        if code.startswith("U+"):
            yield chr(int(code[2:].split()[0].rstrip(","), 16)), str(sheet.cell_value(r, 1)), basic


def main() -> int:
    counts, misses = Counter(), []
    for ch, name, basic in rows():
        expected = {"none": ch, "space": " "}.get(basic, basic)
        if ch in SENDER_RULE:
            counts["s.6.2 sender rule"] += 1
            continue
        if basic in ("N/A", "NA"):
            counts["no conversion in the table"] += 1
            continue
        got = to_latin(ch)
        if got == expected:
            counts["agree"] += 1
        elif expected == "." and got.isalpha():
            counts["wider on purpose: base letter where the table has a full stop"] += 1
        else:
            counts["differ"] += 1
            misses.append(f"U+{ord(ch):04X} {name}: table {expected!r}, ours {got!r}")
    print(dict(counts))
    print("\n".join(misses[:60]))
    return 0 if not misses else 1


if __name__ == "__main__":
    sys.exit(main())
