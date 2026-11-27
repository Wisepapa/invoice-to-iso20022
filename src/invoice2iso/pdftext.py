"""Read a text PDF into rows of cells, keeping where each piece of text sits on the page.

A row is text on one baseline; a cell is a run of text inside a row with no wide gap. Layout-aware
rules use the cells; LLM backends get `Document.text`, where wide gaps become three spaces.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pymupdf

_SAME_ROW = 3.0  # points between baselines that still count as one row
_CELL_GAP = 10.0  # a wider horizontal gap starts a new cell
_BOLD_FLAG = 16


@dataclass(frozen=True)
class Cell:
    x0: float
    x1: float
    text: str
    size: float
    bold: bool


@dataclass(frozen=True)
class Row:
    y: float
    cells: tuple[Cell, ...]

    @property
    def text(self) -> str:
        return "   ".join(cell.text for cell in self.cells)


@dataclass(frozen=True)
class Document:
    rows: tuple[Row, ...]
    page_height: float = 842.0

    @property
    def text(self) -> str:
        return "\n".join(row.text for row in self.rows)


def _spans(page: pymupdf.Page, y_offset: float) -> list[tuple[float, float, float, str, float, bool]]:
    spans = []
    for block in page.get_text("dict")["blocks"]:
        for line in block.get("lines", []):
            for span in line["spans"]:
                text = span["text"]
                if not text.strip():
                    continue
                x0, _, x1, _ = span["bbox"]
                bold = bool(span["flags"] & _BOLD_FLAG) or "bold" in span["font"].lower()
                spans.append((span["origin"][1] + y_offset, x0, x1, text, span["size"], bold))
    return spans


def _rows(spans: list[tuple[float, float, float, str, float, bool]]) -> tuple[Row, ...]:
    rows: list[list] = []
    for span in sorted(spans):
        if rows and span[0] - rows[-1][0][0] <= _SAME_ROW:
            rows[-1].append(span)
        else:
            rows.append([span])
    out = []
    for row in rows:
        cells: list[Cell] = []
        for _, x0, x1, text, size, bold in sorted(row, key=lambda s: s[1]):
            if cells and x0 - cells[-1].x1 < _CELL_GAP:
                last = cells[-1]
                joiner = "" if x0 - last.x1 < 0.5 or text.startswith(" ") or last.text.endswith(" ") else " "
                cells[-1] = Cell(
                    last.x0, x1, (last.text + joiner + text), max(last.size, size), last.bold or bold
                )
            else:
                cells.append(Cell(x0, x1, text, size, bold))
        cleaned = tuple(
            Cell(
                c.x0,
                c.x1,
                " ".join(c.text.split()) if "    " not in c.text else c.text.strip(),
                c.size,
                c.bold,
            )
            for c in cells
        )
        out.append(Row(row[0][0], cleaned))
    return tuple(out)


def read_pdf(path: Path | str) -> Document:
    with pymupdf.open(path) as doc:
        spans = []
        height = doc[0].rect.height if len(doc) else 842.0
        for number, page in enumerate(doc):
            spans += _spans(page, number * 10_000)
    return Document(_rows(spans), height)
